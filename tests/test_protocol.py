"""Tests for parsing Bottango Driver-API command lines and building replies.

Command names/params follow Bottango's reference CommandParse.py. Only the
servo-relevant subset is modeled as concrete commands; everything else parses to
Ignored (still acknowledged with OK so Bottango isn't blocked).
"""
import pytest

from bottango_maestro import protocol as P


def test_handshake_parse_and_reply():
    cmd = P.parse_line("hRQ,839201")
    assert isinstance(cmd, P.Handshake)
    assert cmd.code == "839201"
    assert P.reply_for(cmd, "CUSTOM9") == "btngoHSK,CUSTOM9,839201,1\nOK\n"


def test_register_servo():
    cmd = P.parse_line("rSVPin,0,1000,2000,5000,1500")
    assert isinstance(cmd, P.RegisterServo)
    assert cmd.identifier == "0"
    assert cmd.min_signal == 1000
    assert cmd.max_signal == 2000
    assert cmd.max_signal_change_per_second == 5000
    assert cmd.starting_signal == 1500
    assert P.reply_for(cmd, "CUSTOM9") == "OK\n"


def test_update_bounds():
    cmd = P.parse_line("upE,3,900,2100,6000")
    assert isinstance(cmd, P.UpdateBounds)
    assert cmd.identifier == "3"
    assert (cmd.min_signal, cmd.max_signal, cmd.max_signal_change_per_second) == (900, 2100, 6000)


def test_deregister_and_clear():
    assert isinstance(P.parse_line("xE"), P.DeregisterAll)
    assert P.parse_line("xUE,2") == P.DeregisterOne("2")
    assert isinstance(P.parse_line("xC"), P.ClearAll)
    assert P.parse_line("xUC,2") == P.ClearOne("2")


def test_set_curve_scales_movement_by_8192():
    # movements/control-Y divided by 8192; control-X stays raw ms; offset/duration raw.
    cmd = P.parse_line("sC,0,100,600,0,200,0,8192,-200,0")
    assert isinstance(cmd, P.SetCurve)
    assert cmd.identifier == "0"
    assert cmd.start_offset == 100
    assert cmd.duration == 600
    assert cmd.start_movement == pytest.approx(0.0)
    assert cmd.start_control_x == 200
    assert cmd.start_control_y == pytest.approx(0.0)
    assert cmd.end_movement == pytest.approx(1.0)
    assert cmd.end_control_x == -200
    assert cmd.end_control_y == pytest.approx(0.0)


def test_set_curve_scales_control_y():
    cmd = P.parse_line("sC,1,0,1000,2048,0,2048,6144,0,-2048")
    assert cmd.start_movement == pytest.approx(0.25)
    assert cmd.start_control_y == pytest.approx(0.25)
    assert cmd.end_movement == pytest.approx(0.75)
    assert cmd.end_control_y == pytest.approx(-0.25)


def test_set_instant_curve():
    cmd = P.parse_line("sCI,4,4096")
    assert isinstance(cmd, P.SetInstant)
    assert cmd.identifier == "4"
    assert cmd.end_movement == pytest.approx(0.5)


def test_time_sync():
    cmd = P.parse_line("tSYN,123456")
    assert isinstance(cmd, P.TimeSync)
    assert cmd.sync_time_ms == 123456


def test_sync_motor_is_noop_command():
    cmd = P.parse_line("sycM,0")
    assert isinstance(cmd, P.SyncMotor)
    assert P.reply_for(cmd, "CUSTOM9") == "OK\n"


def test_stop():
    assert isinstance(P.parse_line("STOP"), P.Stop)


def test_out_of_scope_command_is_ignored_but_acked():
    cmd = P.parse_line("rSTPin,0,1,2,3,100,200,300,400")
    assert isinstance(cmd, P.Ignored)
    assert cmd.name == "rSTPin"
    assert P.reply_for(cmd, "CUSTOM9") == "OK\n"


def test_blank_lines_parse_to_none():
    assert P.parse_line("") is None
    assert P.parse_line("   ") is None
    assert P.parse_line("\r") is None
