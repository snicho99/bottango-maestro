"""Tests for the Bezier curve evaluation.

Mirrors Bottango's reference `BottangoNetworkedDriver/src/BezierCurve.py`:
control points are OFFSETS from the anchors, Y values are normalized movement in
[0, 1], control-X values are raw millisecond offsets, and X(u)=t is solved by
bisection to within 1 ms.
"""
import pytest

from bottango_maestro.bezier import Curve, lerp


def test_lerp_basic():
    assert lerp(0, 10, 0.0) == 0
    assert lerp(0, 10, 1.0) == 10
    assert lerp(0, 10, 0.5) == 5
    assert lerp(100, 200, 0.25) == 125


def test_evaluate_for_u_endpoints():
    # De Casteljau at u=0 -> start anchor, at u=1 -> end anchor, exactly.
    c = Curve(1000, 600, 0.0, 200, 0.3333, 1.0, -200, -0.3333)
    x0, y0 = c.evaluate_for_u(0.0)
    x1, y1 = c.evaluate_for_u(1.0)
    assert x0 == pytest.approx(1000)
    assert y0 == pytest.approx(0.0)
    assert x1 == pytest.approx(1600)  # startTime + duration
    assert y1 == pytest.approx(1.0)


def test_evaluate_endpoints_by_time():
    c = Curve(1000, 600, 0.2, 200, 0.2667, 0.8, -200, -0.2667)
    assert c.evaluate(1000) == pytest.approx(0.2, abs=0.01)
    assert c.evaluate(1600) == pytest.approx(0.8, abs=0.01)


def test_evaluate_linear_curve_midpoints():
    # Evenly-spaced collinear control points -> a straight, uniformly-timed ramp.
    # startY=0, endY=1 over 1000..1600ms; controls at +/- duration/3 and +/- dy/3.
    c = Curve(1000, 600, 0.0, 200, 1 / 3, 1.0, -200, -1 / 3)
    assert c.evaluate(1300) == pytest.approx(0.5, abs=0.01)   # midpoint time
    assert c.evaluate(1150) == pytest.approx(0.25, abs=0.01)  # quarter
    assert c.evaluate(1450) == pytest.approx(0.75, abs=0.01)  # three-quarter


def test_evaluate_stays_in_movement_range():
    c = Curve(0, 1000, 0.1, 300, 0.4, 0.9, -300, -0.4)
    for t in range(0, 1001, 50):
        y = c.evaluate(t)
        assert -0.01 <= y <= 1.01


def test_instant_curve_zero_duration_returns_end():
    # setInstantCurve builds a degenerate zero-duration curve; must not hang.
    c = Curve(5000, 0, 0.42, 0, 0, 0.42, 0, 0)
    assert c.evaluate(5000) == pytest.approx(0.42)


def test_expired_and_in_range():
    c = Curve(1000, 500, 0.0, 0, 0, 1.0, 0, 0)
    assert c.end_time == 1500
    assert not c.expired(1400)
    assert c.expired(1600)
    assert c.in_range(1000)
    assert c.in_range(1500)
    assert not c.in_range(999)
    assert not c.in_range(1501)


def test_evaluate_terminates_on_pathological_controls():
    # Non-monotonic X from extreme control offsets must not loop forever.
    c = Curve(0, 100, 0.0, 500, 2.0, 1.0, -500, -2.0)
    y = c.evaluate(50)
    assert isinstance(y, float)
