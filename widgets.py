"""Virtual controls driven by motion states.

KCF drives a horizontal slider, CSRT drives a circle radius. This module only
updates a scalar and draws it: it never opens a camera, creates a tracker or
decides the motion label. Labels come from ``motion.MotionJudge`` and are
consumed here as-is.

Contract (roadmap 4.1 and 4.4 item 9):

- slider starts at 0.5 and stays within [0, 1], moving by +/-slider_speed*dt
- circle radius starts at 45 and stays within [20, 90], moving by
  +/-radius_speed*dt
- STILL, UNKNOWN and LOST leave the value unchanged (frozen control)

``draw_control`` mutates the canvas it receives. Callers must pass the copy
returned by ``overlay.draw_overlay``; the frame handed to the tracker must stay
undrawn.
"""

from __future__ import annotations

import math
from numbers import Real

import cv2

TASKS = ("kcf", "csrt")

SLIDER_INITIAL = 0.5
SLIDER_MIN = 0.0
SLIDER_MAX = 1.0

RADIUS_INITIAL = 45.0
RADIUS_MIN = 20.0
RADIUS_MAX = 90.0

#: States that leave the control untouched. UNKNOWN means the history is too
#: short, LOST means this frame produced no usable box; both freeze the value
#: instead of guessing a direction.
FROZEN_STATES = frozenset({"STILL", "UNKNOWN", "LOST"})

_SLIDER_DIRECTION = {"RIGHT": 1.0, "LEFT": -1.0}
_RADIUS_DIRECTION = {"APPROACH": 1.0, "AWAY": -1.0}

_SLIDER_SPEED_KEY = "slider_speed"
_RADIUS_SPEED_KEY = "radius_speed"

_SLIDER_TRACK_COLOR = (200, 200, 200)
_SLIDER_KNOB_COLOR = (0, 200, 255)
_CIRCLE_COLOR = (0, 200, 255)
_TEXT_COLOR = (255, 255, 255)


def _limits(task: str) -> tuple[float, float]:
    """Return the inclusive (low, high) range for the task's control."""
    if task == "kcf":
        return SLIDER_MIN, SLIDER_MAX
    if task == "csrt":
        return RADIUS_MIN, RADIUS_MAX
    raise ValueError(f"Unknown task for control: {task!r}")


def _speed(task: str, config) -> float:
    """Read the per-second speed for the task, rejecting unusable values."""
    key = _SLIDER_SPEED_KEY if task == "kcf" else _RADIUS_SPEED_KEY
    try:
        raw = config[key]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Config must provide {key} for task {task!r}") from exc
    if isinstance(raw, bool) or not isinstance(raw, Real):
        raise ValueError(f"{key} must be a number, got {raw!r}")
    speed = float(raw)
    if not math.isfinite(speed) or speed < 0:
        raise ValueError(f"{key} must be a finite nonnegative number, got {speed!r}")
    return speed


def _finite_or_none(value):
    if isinstance(value, bool) or not isinstance(value, Real):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def initial_control(task: str) -> float:
    """Return the starting value for the task's control."""
    if task == "kcf":
        return SLIDER_INITIAL
    if task == "csrt":
        return RADIUS_INITIAL
    raise ValueError(f"Unknown task for control: {task!r}")


def update_control(task: str, state: str, dt_s: float,
                   value: float, config: dict) -> float:
    """Advance the control by one frame and return the new value.

    Frozen states and states that do not belong to this task leave the value
    untouched. A nonpositive or nonfinite ``dt_s`` contributes no motion, which
    covers both the frame right after a reset and the ROI-selection pause.
    """
    low, high = _limits(task)
    speed = _speed(task, config)

    current = _finite_or_none(value)
    if current is None:
        current = initial_control(task)
    current = min(high, max(low, current))

    dt = _finite_or_none(dt_s)
    if dt is None or dt <= 0.0:
        return current

    table = _SLIDER_DIRECTION if task == "kcf" else _RADIUS_DIRECTION
    direction = table.get(state)
    if direction is None:
        # Covers STILL / UNKNOWN / LOST and any label that does not belong to
        # this task; the control holds its value rather than moving blindly.
        return current

    return min(high, max(low, current + direction * speed * dt))


def _slider_geometry(canvas):
    height, width = canvas.shape[:2]
    margin = max(12, min(60, width // 8))
    baseline = height - max(18, min(46, height // 8))
    return margin, width - margin, baseline


def draw_control(canvas, task: str, value: float) -> None:
    """Draw the control in place on ``canvas`` (a BGR uint8 image copy)."""
    if task == "kcf":
        _draw_slider(canvas, value)
    elif task == "csrt":
        _draw_circle(canvas, value)
    else:
        raise ValueError(f"Unknown task for control: {task!r}")


def _draw_slider(canvas, value: float) -> None:
    low, high = SLIDER_MIN, SLIDER_MAX
    current = _finite_or_none(value)
    current = SLIDER_INITIAL if current is None else min(high, max(low, current))

    left, right, baseline = _slider_geometry(canvas)
    if right <= left:
        return

    cv2.line(canvas, (left, baseline), (right, baseline), _SLIDER_TRACK_COLOR, 4)

    span = right - left
    ratio = (current - low) / (high - low) if high > low else 0.0
    knob_x = int(round(left + ratio * span))
    knob_half = max(4, min(12, span // 24))
    cv2.rectangle(canvas, (knob_x - knob_half, baseline - knob_half * 2),
                  (knob_x + knob_half, baseline + knob_half * 2),
                  _SLIDER_KNOB_COLOR, -1)

    label = f"SLIDER {current:.2f}"
    cv2.putText(canvas, label, (left, baseline - knob_half * 3 - 6),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, _TEXT_COLOR, 1, cv2.LINE_AA)


def _draw_circle(canvas, value: float) -> None:
    low, high = RADIUS_MIN, RADIUS_MAX
    current = _finite_or_none(value)
    current = RADIUS_INITIAL if current is None else min(high, max(low, current))

    height, width = canvas.shape[:2]
    margin = max(6, min(20, min(height, width) // 12))
    # Shrink the drawing radius on small canvases so the circle stays inside.
    limit = min(int(round(high)), max(1, (min(height, width) - 2 * margin) // 2))
    center_x = width - margin - limit
    center_y = height - margin - limit

    radius = int(round(min(current, float(limit))))
    cv2.circle(canvas, (center_x, center_y), radius, _CIRCLE_COLOR, 2)
    cv2.putText(canvas, f"RADIUS {current:.1f}", (margin, height - margin),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, _TEXT_COLOR, 1, cv2.LINE_AA)
