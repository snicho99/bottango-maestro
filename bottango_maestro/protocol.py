"""Parsing of Bottango Driver-API command lines into structured commands.

Commands are newline-terminated, comma-separated text. This module is pure: it
turns one line into a command object and builds reply strings. Applying a command
to hardware/state is the dispatcher's job (see dispatch.py).

Only the servo-relevant subset of the API is modeled concretely; every other
recognized-or-not command becomes an ``Ignored`` so the dispatcher can still
acknowledge it with ``OK`` (matching the reference driver, which never leaves a
command unacknowledged).
"""
from __future__ import annotations

from dataclasses import dataclass

# Bottango sends movement as an integer in [0, COMPRESSED_SIGNAL_MAX].
COMPRESSED_SIGNAL_MAX = 8192.0

OK = "OK\n"


# --- Command types ---------------------------------------------------------

@dataclass
class Handshake:
    code: str


@dataclass
class TimeSync:
    sync_time_ms: int


@dataclass
class RegisterServo:
    identifier: str
    min_signal: int
    max_signal: int
    max_signal_change_per_second: int
    starting_signal: int


@dataclass
class UpdateBounds:
    identifier: str
    min_signal: int
    max_signal: int
    max_signal_change_per_second: int


@dataclass
class DeregisterAll:
    pass


@dataclass
class DeregisterOne:
    identifier: str


@dataclass
class ClearAll:
    pass


@dataclass
class ClearOne:
    identifier: str


@dataclass
class SetCurve:
    identifier: str
    start_offset: int      # ms, relative to the last time-sync
    duration: int          # ms
    start_movement: float  # normalized [0, 1]
    start_control_x: int   # ms offset
    start_control_y: float # normalized offset
    end_movement: float
    end_control_x: int
    end_control_y: float


@dataclass
class SetInstant:
    identifier: str
    end_movement: float  # normalized [0, 1]


@dataclass
class SyncMotor:
    identifier: str  # currently a no-op (unsupported in the reference driver)


@dataclass
class Stop:
    pass


@dataclass
class Ignored:
    name: str  # a recognized-but-out-of-scope or unknown command


# --- Parsing ---------------------------------------------------------------

def _movement(raw: str) -> float:
    return int(raw) / COMPRESSED_SIGNAL_MAX


def parse_line(line: str):
    """Parse one command line. Returns a command object, or None for blanks."""
    line = line.strip()
    if not line:
        return None

    parts = line.split(",")
    name = parts[0]

    if name == "hRQ":
        return Handshake(code=parts[1])
    if name == "tSYN":
        return TimeSync(sync_time_ms=int(parts[1]))
    if name == "rSVPin":
        return RegisterServo(
            identifier=parts[1],
            min_signal=int(parts[2]),
            max_signal=int(parts[3]),
            max_signal_change_per_second=int(parts[4]),
            starting_signal=int(parts[5]),
        )
    if name == "upE":
        return UpdateBounds(
            identifier=parts[1],
            min_signal=int(parts[2]),
            max_signal=int(parts[3]),
            max_signal_change_per_second=int(parts[4]),
        )
    if name == "xE":
        return DeregisterAll()
    if name == "xUE":
        return DeregisterOne(identifier=parts[1])
    if name == "xC":
        return ClearAll()
    if name == "xUC":
        return ClearOne(identifier=parts[1])
    if name == "sC":
        return SetCurve(
            identifier=parts[1],
            start_offset=int(parts[2]),
            duration=int(parts[3]),
            start_movement=_movement(parts[4]),
            start_control_x=int(parts[5]),
            start_control_y=_movement(parts[6]),
            end_movement=_movement(parts[7]),
            end_control_x=int(parts[8]),
            end_control_y=_movement(parts[9]),
        )
    if name == "sCI":
        return SetInstant(identifier=parts[1], end_movement=_movement(parts[2]))
    if name == "sycM":
        return SyncMotor(identifier=parts[1] if len(parts) > 1 else "")
    if name == "STOP":
        return Stop()

    return Ignored(name=name)


# --- Replies ---------------------------------------------------------------

def handshake_reply(api_version: str, code: str) -> str:
    """Reply to hRQ: identify ourselves, echo the code, accept live input, ack."""
    return f"btngoHSK,{api_version},{code},1\n{OK}"


def reply_for(command, api_version: str) -> str:
    """The bytes to send back for a parsed command."""
    if isinstance(command, Handshake):
        return handshake_reply(api_version, command.code)
    return OK
