"""Time-window motion decisions on unmirrored tracker boxes (no I/O or drawing)."""

from collections import deque
import math
from numbers import Real


def _finite_number(value):
    return isinstance(value, Real) and not isinstance(value, bool) and math.isfinite(value)


def _at_or_before(value, boundary):
    # Absorb arithmetic roundoff; preserve the actual timestamps and features.
    return value <= boundary or math.isclose(value, boundary, rel_tol=0, abs_tol=1e-12)


def validate_motion_config(config: dict) -> None:
    """Validate motion fields, including the shared baseline/improved warmup budget."""
    for name in ("window_s", "ema_alpha", "confirm_s", "eval_warmup_s",
                 "dx_threshold", "area_ratio_threshold"):
        value = config.get(name)
        if not _finite_number(value):
            raise ValueError(f"{name} must be a finite number (not a boolean)")
        if value < 0 or (name != "confirm_s" and value == 0):
            raise ValueError(f"{name} must be {'nonnegative' if name == 'confirm_s' else 'positive'}")
    if config["ema_alpha"] > 1:
        raise ValueError("ema_alpha must be in (0, 1]")
    if not _at_or_before(config["window_s"] + config["confirm_s"], config["eval_warmup_s"]):
        raise ValueError("eval_warmup_s must cover window_s + confirm_s")


class MotionJudge:
    """EMA followed by a sliding time-window feature and continuous confirmation.

    The caller supplies source timestamps and resized frame width. On tracker API
    failure, pass None (even if the tracker returned a plausible box), or call
    reset and emit LOST in the main loop. Invalid boxes also return LOST and reset.
    Valid observations after reset start with UNKNOWN. Timestamps may be equal,
    but must not go backwards between resets. No tracker success is inferred here.
    """

    def __init__(self, task: str, config: dict):
        if task not in ("kcf", "csrt"):
            raise ValueError(f"Unknown task: {task}")
        validate_motion_config(config)
        self.task = task
        self.window_s = config["window_s"]
        self.ema_alpha = config["ema_alpha"]
        self.confirm_s = config["confirm_s"]
        self.threshold = config["dx_threshold" if task == "kcf" else "area_ratio_threshold"]
        self.reset()

    def reset(self) -> None:
        """Clear the EMA, window, candidate timer and previously confirmed direction."""
        self._history = deque()
        self._ema = None
        self._last_timestamp = None
        self._state = "STILL"
        self._candidate = None
        self._candidate_since = None

    def update(self, bbox: tuple, timestamp_s: float, frame_width: int) -> dict:
        if not _finite_number(timestamp_s) or timestamp_s < 0:
            raise ValueError("timestamp_s must be finite and nonnegative")
        if self._last_timestamp is not None and timestamp_s < self._last_timestamp:
            raise ValueError("timestamp_s must not go backwards; reset before a new sequence")
        if not _finite_number(frame_width) or frame_width <= 0:
            raise ValueError("frame_width must be finite and positive")

        valid = (bbox is not None and len(bbox) == 4
                 and all(_finite_number(value) for value in bbox)
                 and bbox[2] > 0 and bbox[3] > 0)
        if valid:
            x, _, width, height = map(float, bbox)
            observation = (x + width / 2) / frame_width if self.task == "kcf" else width * height
            valid = math.isfinite(observation) and (self.task == "kcf" or observation > 0)
        if not valid:
            self.reset()
            return {"state": "LOST", "feature": None, "ready": False}

        first_observation = self._ema is None
        self._last_timestamp = timestamp_s
        self._ema = (observation if self._ema is None else
                     self.ema_alpha * observation + (1 - self.ema_alpha) * self._ema)
        self._history.append((timestamp_s, self._ema))
        if first_observation:
            return {"state": "UNKNOWN", "feature": None, "ready": False}
        cutoff = timestamp_s - self.window_s
        # Keep the nearest sample at/before the cutoff plus all newer samples.
        while len(self._history) > 1 and _at_or_before(self._history[1][0], cutoff):
            self._history.popleft()
        if not _at_or_before(self._history[0][0], cutoff):
            return {"state": "UNKNOWN", "feature": None, "ready": False}

        reference = self._history[0][1]
        feature = self._ema - reference if self.task == "kcf" else self._ema / reference - 1
        if _at_or_before(abs(feature), self.threshold):
            candidate = "STILL"
        elif feature > 0:
            candidate = "RIGHT" if self.task == "kcf" else "APPROACH"
        else:
            candidate = "LEFT" if self.task == "kcf" else "AWAY"
        if candidate != self._candidate:
            self._candidate, self._candidate_since = candidate, timestamp_s
        if _at_or_before(self._candidate_since + self.confirm_s, timestamp_s):
            self._state = candidate
        return {"state": self._state, "feature": feature, "ready": True}
