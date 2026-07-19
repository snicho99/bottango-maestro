"""Tests for movement->signal->quarter-microsecond conversion and slew limiting.

Mirrors the mapping in Bottango's reference Effector.py:
    signal = lerp(minSignal, maxSignal, movement)   # movement in [0, 1]
    signal = speedLimit(signal)                      # clamp rate of change + bounds
and the Maestro compact protocol, whose Set Target value is in quarter-microseconds.
"""
import pytest

from bottango_maestro.conversion import (
    apply_slew,
    movement_to_signal,
    signal_us_to_quarter_us,
)


def test_movement_to_signal_endpoints_and_mid():
    assert movement_to_signal(0.0, 1000, 2000) == pytest.approx(1000)
    assert movement_to_signal(1.0, 1000, 2000) == pytest.approx(2000)
    assert movement_to_signal(0.5, 1000, 2000) == pytest.approx(1500)
    assert movement_to_signal(0.25, 1000, 2000) == pytest.approx(1250)


def test_signal_us_to_quarter_us():
    assert signal_us_to_quarter_us(1500) == 6000
    assert signal_us_to_quarter_us(1000) == 4000
    assert signal_us_to_quarter_us(2000) == 8000
    # quarter-microsecond resolution is preserved (not rounded to whole us first)
    assert signal_us_to_quarter_us(1000.25) == 4001
    assert signal_us_to_quarter_us(1499.9) == pytest.approx(6000, abs=1)


def test_slew_within_budget_returns_target():
    # change (100) is within the per-tick budget (500/s * 1s = 500)
    assert apply_slew(1000, 1100, 500, 1.0, 500, 2500) == pytest.approx(1100)


def test_slew_limits_forward_motion():
    # want to jump 1000us but only 100us/tick allowed
    assert apply_slew(1000, 2000, 100, 1.0, 500, 2500) == pytest.approx(1100)


def test_slew_limits_backward_motion():
    assert apply_slew(2000, 1000, 100, 1.0, 500, 2500) == pytest.approx(1900)


def test_slew_scales_with_elapsed_time():
    # 100us/s over 0.5s -> 50us budget
    assert apply_slew(1000, 2000, 100, 0.5, 500, 2500) == pytest.approx(1050)


def test_slew_clamps_to_bounds():
    # target above max, unlimited rate -> clamped to max_signal
    assert apply_slew(1900, 3000, 100000, 1.0, 500, 2000) == pytest.approx(2000)
    # target below min
    assert apply_slew(600, 100, 100000, 1.0, 500, 2000) == pytest.approx(500)
