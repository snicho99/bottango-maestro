"""Shared channel state — the single source of truth for the whole app.

The Bottango client mutates it, the interpolation loop reads/updates it and drives
the Maestro from it, and the display renders it. Keeping all live state here (rather
than scattered across the I/O layers) is what lets a future web broadcaster read the
same data without a refactor.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ChannelState:
    identifier: str          # Bottango effector identifier (as sent)
    channel: int             # resolved Maestro channel number
    min_signal: float        # microseconds
    max_signal: float        # microseconds
    max_signal_change_per_second: float
    current_signal: float    # microseconds
    current_movement: float = 0.0    # last evaluated normalized movement [0, 1]
    current_target_qus: int = 0      # last value written to the Maestro (quarter-us)
    last_signal_set_time: float = 0.0  # wall seconds, for slew limiting
    last_update: float = 0.0         # wall seconds, for the display "updated" column
    curves: list = field(default_factory=list)  # active bezier.Curve objects


class ServerClock:
    """Tracks Bottango's animation timeline via periodic tSYN messages.

    ``now_ms()`` is an injectable wall/monotonic clock in milliseconds (only
    differences are used, so a monotonic source is fine).
    """

    def __init__(self, now_ms):
        self._now_ms = now_ms
        self.last_sync_time = 0
        self._last_sync_wall_ms = None

    def sync(self, sync_time_ms: int) -> None:
        self.last_sync_time = sync_time_ms
        self._last_sync_wall_ms = self._now_ms()

    def server_time(self):
        """Current position on Bottango's timeline (ms), or None before first sync."""
        if self._last_sync_wall_ms is None:
            return None
        return self.last_sync_time + (self._now_ms() - self._last_sync_wall_ms)
