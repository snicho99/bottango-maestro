"""Pololu Maestro serial output using the compact protocol.

Only the ``Set Target`` command (0x84) is needed to drive servos. We talk to the
Maestro's *Command* port (the board must be in USB Dual Port mode). Port names
differ per OS, so we auto-detect by Pololu's USB vendor id (0x1FFB) and prefer the
port whose description mentions "Command".
"""
from __future__ import annotations

import queue
import threading

import serial
from serial.tools import list_ports

POLOLU_VENDOR_ID = 0x1FFB
# Set Target payload bytes are 7-bit each -> 14-bit target range.
MAESTRO_TARGET_MAX = 0x3FFF  # 16383


def encode_set_target(channel: int, target_quarter_us: int) -> bytes:
    """Encode a compact-protocol Set Target command.

    Byte layout: 0x84, channel, target bits 0-6, target bits 7-13.
    ``target_quarter_us`` is clamped to the valid 14-bit range.
    """
    target = max(0, min(int(target_quarter_us), MAESTRO_TARGET_MAX))
    return bytes([0x84, channel & 0x7F, target & 0x7F, (target >> 7) & 0x7F])


def select_command_port(ports) -> str | None:
    """Choose the Maestro Command port from an iterable of pyserial port infos.

    Prefers a Pololu port whose description contains "Command"; otherwise falls
    back to the lowest-named Pololu port (the Command port enumerates first in
    Dual Port mode). Returns the device string, or None if no Maestro is found.
    """
    pololu = [p for p in ports if getattr(p, "vid", None) == POLOLU_VENDOR_ID]
    if not pololu:
        return None

    command_ports = [
        p for p in pololu if "command" in (p.description or "").lower()
    ]
    if command_ports:
        return sorted(command_ports, key=lambda p: p.device)[0].device

    return sorted(pololu, key=lambda p: p.device)[0].device


def find_command_port() -> str | None:
    """Auto-detect the Maestro Command port on this machine."""
    return select_command_port(list_ports.comports())


class Maestro:
    """Wrapper over a pyserial connection to a Maestro Command port.

    ``set_target`` only enqueues the encoded bytes and returns immediately; a
    dedicated background thread performs the blocking serial write, so calling it
    from the asyncio event loop never stalls interpolation or the display.
    """

    def __init__(self, port: str, baudrate: int = 115200):
        # The Command port is USB CDC and ignores baudrate, but pyserial needs one.
        self.port = port
        self._serial = serial.Serial(port, baudrate, timeout=1)
        self._queue: queue.Queue[bytes] = queue.Queue()
        self._running = True
        self._thread = threading.Thread(target=self._writer_loop, daemon=True)
        self._thread.start()

    def set_target(self, channel: int, target_quarter_us: int) -> None:
        self._queue.put_nowait(encode_set_target(channel, target_quarter_us))

    def _writer_loop(self) -> None:
        while self._running:
            try:
                data = self._queue.get(timeout=0.2)
            except queue.Empty:
                continue
            try:
                self._serial.write(data)
            except Exception:
                # Keep the thread alive across transient serial hiccups.
                pass

    def close(self) -> None:
        self._running = False
        self._thread.join(timeout=1.0)
        try:
            self._serial.close()
        except Exception:
            pass


class MockMaestro:
    """Drop-in Maestro replacement that records writes instead of doing I/O.

    Used for board-free runs and tests; channel state for the display is tracked
    separately in the registry, so this only needs to satisfy the interface.
    """

    def __init__(self):
        self.writes: list[tuple[int, int]] = []

    def set_target(self, channel: int, target_quarter_us: int) -> None:
        self.writes.append((channel, target_quarter_us))

    def close(self) -> None:
        pass
