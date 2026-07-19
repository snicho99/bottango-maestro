"""Tests for command dispatch: parsed commands mutate the registry and drive
the (mock) Maestro. Time is injected so curve playback is deterministic.
"""
import pytest

from bottango_maestro import protocol as P
from bottango_maestro.dispatch import Dispatcher
from bottango_maestro.maestro import MockMaestro


class FakeClock:
    """Callable millisecond clock we can advance by hand."""
    def __init__(self, ms=0.0):
        self.ms = ms

    def __call__(self):
        return self.ms


def make_dispatcher(channel_map=None):
    clock = FakeClock(0.0)
    maestro = MockMaestro()
    disp = Dispatcher(maestro, api_version="CUSTOM9", channel_map=channel_map, now_ms=clock)
    return disp, maestro, clock


def test_register_creates_channel_and_sends_start_position():
    disp, maestro, _ = make_dispatcher()
    disp.handle(P.parse_line("rSVPin,0,1000,2000,5000,1000"))
    assert "0" in disp.channels
    st = disp.channels["0"]
    assert st.channel == 0
    assert st.current_signal == 1000
    # starting 1000us -> 4000 quarter-us written immediately
    assert maestro.writes[-1] == (0, 4000)


def test_channel_map_override():
    disp, maestro, _ = make_dispatcher(channel_map={"0": 3})
    disp.handle(P.parse_line("rSVPin,0,1000,2000,5000,1500"))
    assert disp.channels["0"].channel == 3
    assert maestro.writes[-1] == (3, 6000)


def test_handshake_reply_passthrough_no_side_effects():
    disp, _, _ = make_dispatcher()
    reply = disp.handle(P.parse_line("hRQ,42"))
    assert reply == "btngoHSK,CUSTOM9,42,1\nOK\n"
    assert disp.channels == {}


def test_curve_playback_interpolates_to_midpoint():
    disp, maestro, clock = make_dispatcher()
    disp.handle(P.parse_line("tSYN,0"))
    # large max-change so the slew limiter doesn't interfere
    disp.handle(P.parse_line("rSVPin,0,1000,2000,1000000,1000"))
    # linear ramp 0->1 over 0..1000ms (evenly-spaced collinear controls)
    disp.handle(P.SetCurve("0", 0, 1000, 0.0, 333, 1 / 3, 1.0, -333, -1 / 3))

    clock.ms = 500  # server timeline now at 500ms -> midpoint
    disp.update()
    ch, qus = maestro.writes[-1]
    assert ch == 0
    assert qus == pytest.approx(6000, abs=8)  # ~1500us


def test_set_instant_targets_immediately():
    disp, maestro, clock = make_dispatcher()
    disp.handle(P.parse_line("tSYN,0"))
    disp.handle(P.parse_line("rSVPin,0,1000,2000,1000000,1000"))
    disp.handle(P.parse_line("sCI,0,4096"))  # 0.5 -> 1500us

    clock.ms = 10
    disp.update()
    assert maestro.writes[-1][1] == pytest.approx(6000, abs=8)


def test_deregister_and_clear():
    disp, _, _ = make_dispatcher()
    disp.handle(P.parse_line("tSYN,0"))
    disp.handle(P.parse_line("rSVPin,0,1000,2000,5000,1500"))
    disp.handle(P.SetCurve("0", 0, 1000, 0.0, 0, 0.0, 1.0, 0, 0.0))
    assert disp.channels["0"].curves

    disp.handle(P.parse_line("xUC,0"))
    assert not disp.channels["0"].curves

    disp.handle(P.parse_line("xUE,0"))
    assert "0" not in disp.channels


def test_stop_clears_all_curves():
    disp, _, _ = make_dispatcher()
    disp.handle(P.parse_line("tSYN,0"))
    disp.handle(P.parse_line("rSVPin,0,1000,2000,5000,1500"))
    disp.handle(P.parse_line("rSVPin,1,1000,2000,5000,1500"))
    disp.handle(P.SetCurve("0", 0, 1000, 0.0, 0, 0.0, 1.0, 0, 0.0))
    disp.handle(P.SetCurve("1", 0, 1000, 0.0, 0, 0.0, 1.0, 0, 0.0))
    disp.handle(P.parse_line("STOP"))
    assert all(not st.curves for st in disp.channels.values())


def test_update_before_sync_is_noop():
    disp, maestro, clock = make_dispatcher()
    disp.handle(P.parse_line("rSVPin,0,1000,2000,5000,1500"))
    maestro.writes.clear()
    disp.update()  # no tSYN yet -> server_time is None
    assert maestro.writes == []
