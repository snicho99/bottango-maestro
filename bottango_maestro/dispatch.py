"""Applies parsed Bottango commands to shared state and drives the Maestro.

``Dispatcher.handle`` mutates the channel registry in response to commands and
returns the reply string to send back. ``Dispatcher.update`` is the interpolation
tick: it samples each channel's active curve, converts to a servo signal (with
rate limiting), and writes the result to the Maestro. The curve-selection logic
mirrors Bottango's reference Effector.update.
"""
from __future__ import annotations

import time

from . import protocol as P
from .bezier import Curve
from .conversion import apply_slew, movement_to_signal, signal_us_to_quarter_us
from .state import ChannelState, ServerClock


def _default_now_ms() -> float:
    return time.monotonic() * 1000.0


class Dispatcher:
    def __init__(self, maestro, api_version="CUSTOM9", channel_map=None, now_ms=None):
        self.maestro = maestro
        self.api_version = api_version
        self.channel_map = channel_map or {}
        self._now_ms = now_ms or _default_now_ms
        self.clock = ServerClock(self._now_ms)
        self.channels: dict[str, ChannelState] = {}
        # Updated by the Bottango client; read by the display.
        self.connection_status = "starting"

    # --- command handling --------------------------------------------------

    def handle(self, command) -> str | None:
        """Apply a parsed command; return the reply to send (or None for blanks)."""
        if command is None:
            return None

        if isinstance(command, P.TimeSync):
            self.clock.sync(command.sync_time_ms)
        elif isinstance(command, P.RegisterServo):
            self._register(command)
        elif isinstance(command, P.UpdateBounds):
            self._update_bounds(command)
        elif isinstance(command, P.DeregisterOne):
            self.channels.pop(command.identifier, None)
        elif isinstance(command, P.DeregisterAll):
            self.channels.clear()
        elif isinstance(command, P.ClearOne):
            state = self.channels.get(command.identifier)
            if state:
                state.curves.clear()
        elif isinstance(command, (P.ClearAll, P.Stop)):
            for state in self.channels.values():
                state.curves.clear()
        elif isinstance(command, P.SetCurve):
            self._set_curve(command)
        elif isinstance(command, P.SetInstant):
            self._set_instant(command)
        # SyncMotor / Ignored / Handshake: no state change here.

        return P.reply_for(command, self.api_version)

    def _resolve_channel(self, identifier: str) -> int:
        if identifier in self.channel_map:
            return int(self.channel_map[identifier])
        return int(identifier)

    def _register(self, cmd: P.RegisterServo) -> None:
        state = ChannelState(
            identifier=cmd.identifier,
            channel=self._resolve_channel(cmd.identifier),
            min_signal=cmd.min_signal,
            max_signal=cmd.max_signal,
            max_signal_change_per_second=cmd.max_signal_change_per_second,
            current_signal=cmd.starting_signal,
        )
        self.channels[cmd.identifier] = state
        # Send the starting position immediately (reference registers then setSignal).
        movement = self._signal_to_movement(cmd.starting_signal, state)
        self._write_signal(state, cmd.starting_signal, movement)

    def _update_bounds(self, cmd: P.UpdateBounds) -> None:
        state = self.channels.get(cmd.identifier)
        if state:
            state.min_signal = cmd.min_signal
            state.max_signal = cmd.max_signal
            state.max_signal_change_per_second = cmd.max_signal_change_per_second

    def _set_curve(self, cmd: P.SetCurve) -> None:
        state = self.channels.get(cmd.identifier)
        if not state:
            return
        start_time = self.clock.last_sync_time + cmd.start_offset
        state.curves.append(
            Curve(
                start_time,
                cmd.duration,
                cmd.start_movement,
                cmd.start_control_x,
                cmd.start_control_y,
                cmd.end_movement,
                cmd.end_control_x,
                cmd.end_control_y,
            )
        )

    def _set_instant(self, cmd: P.SetInstant) -> None:
        state = self.channels.get(cmd.identifier)
        if not state:
            return
        server_now = self.clock.server_time()
        start = server_now if server_now is not None else 0
        state.curves.append(
            Curve(start, 0, cmd.end_movement, 0, 0, cmd.end_movement, 0, 0)
        )

    # --- interpolation tick ------------------------------------------------

    def update(self) -> None:
        """Sample every channel's active curve and drive the Maestro once."""
        server_now = self.clock.server_time()
        if server_now is None:
            return
        for state in self.channels.values():
            self._update_channel(state, server_now)

    def _update_channel(self, state: ChannelState, server_now: float) -> None:
        curve = self._select_curve(state, server_now)
        if curve is None:
            return

        if curve.expired(server_now):
            movement = curve.end_y
        else:
            movement = curve.evaluate(server_now)

        target_signal = movement_to_signal(movement, state.min_signal, state.max_signal)
        elapsed = (self._now_ms() / 1000.0) - state.last_signal_set_time
        signal = apply_slew(
            state.current_signal,
            target_signal,
            state.max_signal_change_per_second,
            elapsed,
            state.min_signal,
            state.max_signal,
        )
        if signal != state.current_signal:
            self._write_signal(state, signal, movement)

    def _select_curve(self, state: ChannelState, server_now: float):
        """Pick the curve to play and prune stale ones (mirrors reference logic)."""
        expired = [c for c in state.curves if c.expired(server_now)]
        in_range = [c for c in state.curves if c.in_range(server_now)]

        if in_range:
            for c in expired:
                state.curves.remove(c)
            return min(in_range, key=lambda c: c.start_time)
        if expired:
            # Hold on the latest-finishing expired curve; drop the rest.
            keep = max(expired, key=lambda c: c.end_time)
            for c in expired:
                if c is not keep:
                    state.curves.remove(c)
            return keep
        return None

    # --- helpers -----------------------------------------------------------

    def _write_signal(self, state: ChannelState, signal: float, movement: float) -> None:
        qus = signal_us_to_quarter_us(signal)
        state.current_signal = signal
        state.current_movement = movement
        state.current_target_qus = qus
        now_s = self._now_ms() / 1000.0
        state.last_signal_set_time = now_s
        state.last_update = now_s
        self.maestro.set_target(state.channel, qus)

    @staticmethod
    def _signal_to_movement(signal: float, state: ChannelState) -> float:
        span = state.max_signal - state.min_signal
        if span == 0:
            return 0.0
        return (signal - state.min_signal) / span
