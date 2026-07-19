"""Cubic Bezier motion-curve evaluation.

Faithful port of Bottango's reference ``BottangoNetworkedDriver/src/BezierCurve.py``.

A curve is defined by two anchor points and two control points expressed as
*offsets* from those anchors:

    P0 = (startTime,            startY)
    P1 = (startTime + startControlX, startY + startControlY)
    P2 = (endTime   + endControlX,   endY   + endControlY)
    P3 = (endTime,              endY)

X (time) is in milliseconds; Y (movement) is normalized to [0, 1] (Bottango's raw
0-8192 movement value is divided by 8192 before it reaches this class). To sample
the curve at a wall-clock time we solve X(u) = t for the Bezier parameter u by
bisection (to within 1 ms) and then read Y(u).
"""
from __future__ import annotations

# Bisection converges in ~log2(duration_ms) steps; this cap is only a guard
# against pathological / non-monotonic control offsets.
_MAX_BISECTION_ITERS = 100


def lerp(start: float, end: float, u: float) -> float:
    """Linear interpolation, matching the reference SocketDriverLerp.lerp."""
    return (end - start) * u + start


class Curve:
    def __init__(
        self,
        start_time: float,
        duration: float,
        start_y: float,
        start_control_x: float,
        start_control_y: float,
        end_y: float,
        end_control_x: float,
        end_control_y: float,
    ) -> None:
        self.start_time = start_time
        self.duration = duration
        self.start_y = start_y
        self.start_control_x = start_control_x
        self.start_control_y = start_control_y
        self.end_y = end_y
        self.end_control_x = end_control_x
        self.end_control_y = end_control_y
        self.end_time = start_time + duration
        self._last_u = 0.5

    def expired(self, time: float) -> bool:
        return time > self.end_time

    def in_range(self, time: float) -> bool:
        return self.start_time <= time <= self.end_time

    def evaluate(self, time: float) -> float:
        """Return the normalized movement value [0, 1] at ``time`` (ms)."""
        # Degenerate zero-duration curve (instant target): X is constant, so the
        # bisection below can't home in on t -- short-circuit to the end value.
        if self.duration <= 0:
            return self.end_y

        u_lower = 0.0
        u_upper = 1.0
        u = self._last_u
        x = time
        last_y = self.end_y

        for _ in range(_MAX_BISECTION_ITERS):
            eval_x, eval_y = self.evaluate_for_u(u)
            last_y = eval_y
            if abs(eval_x - x) < 1:
                self._last_u = u
                return eval_y
            if eval_x > x:
                u_upper = u
            else:
                u_lower = u
            u = (u_upper - u_lower) / 2 + u_lower

        self._last_u = u
        return last_y

    def evaluate_for_u(self, u: float) -> tuple[float, float]:
        """De Casteljau evaluation of the cubic Bezier at parameter ``u``."""
        p11x = lerp(self.start_time, self.start_time + self.start_control_x, u)
        p11y = lerp(self.start_y, self.start_y + self.start_control_y, u)

        p12x = lerp(
            self.start_time + self.start_control_x,
            self.end_time + self.end_control_x,
            u,
        )
        p12y = lerp(
            self.start_y + self.start_control_y,
            self.end_y + self.end_control_y,
            u,
        )

        p13x = lerp(self.end_time + self.end_control_x, self.end_time, u)
        p13y = lerp(self.end_y + self.end_control_y, self.end_y, u)

        p21x = lerp(p11x, p12x, u)
        p21y = lerp(p11y, p12y, u)

        p22x = lerp(p12x, p13x, u)
        p22y = lerp(p12y, p13y, u)

        eval_x = lerp(p21x, p22x, u)
        eval_y = lerp(p21y, p22y, u)
        return eval_x, eval_y
