"""Draw the tracking box, the motion state and the performance counters.

``draw_overlay`` never touches the frame it receives: it works on a copy and
returns that copy. Callers keep the original frame undrawn so the tracker is
fed the same pixels every frame (roadmap 4.1).

Responsibilities (roadmap 3.1): this module only receives data. It does not
read a camera, create a tracker, decide the motion label or read global
configuration.

Boxes use ``(x, y, w, h)`` in resized, non-mirrored coordinates, matching the
rest of the pipeline.
"""

from __future__ import annotations

import math
from numbers import Real

import cv2
import numpy as np

#: BGR colours per confirmed state. Directional states share one colour because
#: what matters on screen is "tracking is healthy" versus "frozen" versus
#: "lost".
STATE_COLORS = {
    "RIGHT": (0, 210, 0),
    "LEFT": (0, 210, 0),
    "APPROACH": (0, 210, 0),
    "AWAY": (0, 210, 0),
    "STILL": (0, 210, 255),
    "UNKNOWN": (200, 200, 200),
    "LOST": (0, 0, 255),
}

DEFAULT_COLOR = (255, 255, 255)
TEXT_COLOR = (255, 255, 255)
_BANNER_ALPHA = 0.45
_FONT = cv2.FONT_HERSHEY_SIMPLEX


def _finite(value):
    """Return ``value`` as a float when it is a usable real number, else None."""
    if isinstance(value, bool) or not isinstance(value, Real):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _state_color(state) -> tuple[int, int, int]:
    if isinstance(state, str):
        return STATE_COLORS.get(state.upper(), DEFAULT_COLOR)
    return DEFAULT_COLOR


def _clip_bbox(bbox, width: int, height: int):
    """Clamp a float box to the image; return None when it has no area."""
    if bbox is None:
        return None
    try:
        values = [float(item) for item in bbox]
    except (TypeError, ValueError):
        return None
    if len(values) != 4 or any(not math.isfinite(v) for v in values):
        return None

    x, y, w, h = values
    if w <= 0 or h <= 0:
        return None

    left = int(round(min(max(x, 0.0), width - 1)))
    top = int(round(min(max(y, 0.0), height - 1)))
    right = int(round(min(max(x + w, 0.0), width - 1)))
    bottom = int(round(min(max(y + h, 0.0), height - 1)))
    if right <= left or bottom <= top:
        return None
    return left, top, right, bottom


def _scale_for(height: int, width: int) -> float:
    """Pick a font scale that stays readable from thumbnail to 1080p."""
    base = min(height, width) / 480.0
    return max(0.35, min(1.1, 0.55 * base + 0.35))


def _draw_banner(canvas, lines, origin, scale: float) -> None:
    """Draw text lines on a translucent dark plate for legibility."""
    if not lines:
        return
    thickness = max(1, int(round(scale * 1.6)))
    sizes = [cv2.getTextSize(text, _FONT, scale, thickness)[0] for text in lines]
    width = max(size[0] for size in sizes)
    line_height = max(size[1] for size in sizes) + max(4, int(round(scale * 8)))
    padding = max(6, int(round(scale * 10)))

    height, canvas_width = canvas.shape[:2]
    left = max(0, origin[0] - padding)
    top = max(0, origin[1] - padding)
    right = min(canvas_width - 1, origin[0] + width + padding)
    bottom = min(height - 1, origin[1] + line_height * len(lines) + padding)
    if right <= left or bottom <= top:
        return

    plate = canvas[top:bottom, left:right]
    dark = np.zeros_like(plate)
    cv2.addWeighted(dark, _BANNER_ALPHA, plate, 1.0 - _BANNER_ALPHA, 0, plate)

    cursor = origin[1] + line_height - padding // 2
    for text in lines:
        cv2.putText(canvas, text, (origin[0], cursor), _FONT, scale,
                    TEXT_COLOR, thickness, cv2.LINE_AA)
        cursor += line_height


def _metric_lines(state, metrics) -> list[str]:
    """Compose the text lines shown next to the state."""
    lines = []
    if isinstance(state, str) and state:
        task = metrics.get("task") if isinstance(metrics, dict) else None
        prefix = task.upper() + "  " if isinstance(task, str) and task else ""
        lines.append(prefix + state.upper())

    details = []
    fps = _finite(metrics.get("fps")) if isinstance(metrics, dict) else None
    if fps is not None and fps > 0:
        details.append(f"ALG FPS {fps:.1f}")
    processing = _finite(metrics.get("processing_ms")) if isinstance(metrics, dict) else None
    if processing is not None and processing >= 0:
        details.append(f"{processing:.1f} ms")
    index = metrics.get("frame_idx") if isinstance(metrics, dict) else None
    if isinstance(index, int) and not isinstance(index, bool) and index >= 0:
        details.append(f"#{index}")
    if details:
        lines.append("  ".join(details))

    feature = _finite(metrics.get("feature")) if isinstance(metrics, dict) else None
    if feature is not None:
        lines.append(f"FEATURE {feature:+.4f}")
    return lines


def draw_overlay(frame, bbox, state: str, metrics: dict = None):
    """Return a drawn copy of ``frame``; the input is never modified.

    ``bbox`` is ``(x, y, w, h)`` or None. ``metrics`` may carry ``task``,
    ``fps`` (algorithm processing rate), ``processing_ms``, ``frame_idx`` and ``feature``; missing or
    unusable entries are simply omitted.
    """
    if not isinstance(frame, np.ndarray):
        raise TypeError("frame must be a numpy array")
    if frame.ndim != 3 or frame.shape[2] != 3:
        raise ValueError("frame must be a BGR image with three channels")

    canvas = frame.copy()
    height, width = canvas.shape[:2]
    color = _state_color(state)
    scale = _scale_for(height, width)
    thickness = max(1, int(round(scale * 3)))

    box = _clip_bbox(bbox, width, height)
    if box is not None:
        left, top, right, bottom = box
        cv2.rectangle(canvas, (left, top), (right, bottom), color, thickness)

    lines = _metric_lines(state, metrics)
    if lines:
        margin = max(8, int(round(scale * 14)))
        # Put the banner above the box when there is room, otherwise below it,
        # so the label does not sit on top of the tracked region.
        origin_y = margin + int(round(scale * 16))
        if box is not None and top < origin_y + int(round(scale * 50)):
            origin_y = min(height - margin, bottom + int(round(scale * 22)))
        _draw_banner(canvas, lines, (margin, origin_y), scale)

    return canvas
