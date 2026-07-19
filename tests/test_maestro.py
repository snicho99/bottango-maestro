"""Tests for the Maestro compact-protocol encoding and port selection.

Real serial I/O and live auto-detection need hardware, so we test only the pure
pieces: the Set Target byte encoding, the MockMaestro, and the Command-vs-TTL
port selection heuristic.
"""
from collections import namedtuple

from bottango_maestro.maestro import (
    MockMaestro,
    encode_set_target,
    select_command_port,
)

FakePort = namedtuple("FakePort", ["device", "vid", "description"])


def test_encode_set_target_neutral():
    # 1500us -> 6000 quarter-us -> low7=0x70, high7=0x2E (Pololu doc example).
    assert encode_set_target(0, 6000) == bytes([0x84, 0x00, 0x70, 0x2E])


def test_encode_set_target_channel_and_split():
    # 4000 quarter-us: 4000 & 0x7F = 32 (0x20); 4000 >> 7 = 31 (0x1F).
    assert encode_set_target(5, 4000) == bytes([0x84, 0x05, 0x20, 0x1F])


def test_encode_set_target_clamps_range():
    assert encode_set_target(0, -100) == bytes([0x84, 0x00, 0x00, 0x00])
    # 16383 is the 14-bit max; anything higher clamps to it.
    assert encode_set_target(0, 999999) == encode_set_target(0, 16383)
    assert encode_set_target(0, 16383) == bytes([0x84, 0x00, 0x7F, 0x7F])


def test_mock_maestro_records_without_io():
    m = MockMaestro()
    m.set_target(3, 6000)
    m.set_target(7, 4000)
    assert m.writes == [(3, 6000), (7, 4000)]


def test_select_command_port_prefers_command_description():
    ports = [
        FakePort("COM4", 0x1FFB, "Pololu Micro Maestro 6-Servo Controller TTL Port"),
        FakePort("COM3", 0x1FFB, "Pololu Micro Maestro 6-Servo Controller Command Port"),
        FakePort("COM1", 0x2341, "Arduino Uno"),
    ]
    assert select_command_port(ports) == "COM3"


def test_select_command_port_falls_back_to_lowest_device():
    # macOS: both ports look identical; the lower-numbered one is the Command port.
    ports = [
        FakePort("/dev/cu.usbmodem00234563", 0x1FFB, "Maestro"),
        FakePort("/dev/cu.usbmodem00234561", 0x1FFB, "Maestro"),
    ]
    assert select_command_port(ports) == "/dev/cu.usbmodem00234561"


def test_select_command_port_ignores_non_pololu():
    ports = [FakePort("COM1", 0x2341, "Arduino Uno")]
    assert select_command_port(ports) is None
