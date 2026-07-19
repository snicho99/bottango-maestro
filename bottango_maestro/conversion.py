"""Value conversions between Bottango movement, servo signal, and Maestro targets.

Pipeline per tick (mirrors Bottango's reference Effector.py):

    movement (0..1)  --movement_to_signal-->  signal (microseconds)
    signal           --apply_slew---------->  rate-limited, bounds-clamped signal
    signal           --signal_us_to_quarter_us-->  Maestro Set Target (quarter-us)

We keep the signal as a float (microseconds) all the way through and only quantize
at the final quarter-microsecond step, so the Maestro's full resolution is retained.
"""
from __future__ import annotations

from .bezier import lerp


def movement_to_signal(movement: float, min_signal: float, max_signal: float) -> float:
    """Map a normalized movement value [0, 1] into the servo's signal range (us)."""
    return lerp(min_signal, max_signal, movement)


def signal_us_to_quarter_us(signal_us: float) -> int:
    """Convert a pulse width in microseconds to Maestro quarter-microsecond units."""
    return round(signal_us * 4)


def apply_slew(
    current_signal: float,
    target_signal: float,
    max_signal_change_per_second: float,
    elapsed_seconds: float,
    min_signal: float,
    max_signal: float,
) -> float:
    """Limit the per-tick change to ``max_signal_change_per_second`` then clamp.

    Faithful to reference Effector.speedLimitSignal, but kept in floating point
    (no whole-microsecond flooring) to preserve quarter-microsecond resolution.
    """
    result = target_signal
    max_change = max_signal_change_per_second * elapsed_seconds

    if abs(current_signal - result) > max_change:
        if current_signal < result:
            result = current_signal + max_change
        else:
            result = current_signal - max_change

    if result > max_signal:
        result = max_signal
    elif result < min_signal:
        result = min_signal
    return result
