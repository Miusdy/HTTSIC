"""KCF/CSRT construction and ROI validation; no drawing or motion decisions."""

import math

import cv2


class TrackingError(RuntimeError):
    """An expected tracker initialization failure."""


def create_tracker(task: str):
    if task == "kcf":
        return cv2.TrackerKCF_create()
    if task == "csrt":
        return cv2.TrackerCSRT_create()
    raise ValueError(f"Unknown task: {task}")


def bbox_valid(bbox) -> bool:
    """Tracker validity is distinct from localization correctness."""
    return (bbox is not None and len(bbox) == 4
            and all(math.isfinite(v) for v in bbox)
            and bbox[2] > 0 and bbox[3] > 0)


def validate_roi(roi, frame_shape) -> tuple:
    if len(roi) != 4 or any(type(v) is not int for v in roi):
        raise ValueError("ROI must contain four integers: x y w h")
    x, y, w, h = roi
    height, width = frame_shape[:2]
    if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > width or y + h > height:
        raise ValueError(f"ROI must lie inside the resized {width}x{height} frame")
    return tuple(roi)


def initialize_tracker(task: str, frame, roi):
    roi = validate_roi(roi, frame.shape)
    tracker = create_tracker(task)
    try:
        result = tracker.init(frame, roi)
    except cv2.error as exc:
        raise TrackingError(f"{task} initialization failed: {exc}") from exc
    # OpenCV's current Python API returns None on success.
    if result is not None and not result:
        raise TrackingError(f"{task} initialization returned failure")
    return tracker
