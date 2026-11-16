"""Native OpenCV input, source timestamps, aspect-preserving resize and video I/O."""

import math
from pathlib import Path
import time

import cv2


class VideoIOError(RuntimeError):
    """An expected input/output failure with an actionable message."""


def positive_fps(value) -> bool:
    return value is not None and math.isfinite(value) and value > 0


def open_camera(index: int, backend: str = "auto"):
    api = {"auto": cv2.CAP_ANY, "dshow": cv2.CAP_DSHOW, "msmf": cv2.CAP_MSMF}
    capture = cv2.VideoCapture(index, api[backend])
    if not capture.isOpened():
        capture.release()
        raise VideoIOError(f"Cannot open camera {index} with backend {backend}")
    capture.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    return capture


def resize_frame(frame, width: int):
    """Resize proportionally, padding one bottom row if needed for even dimensions."""
    if type(width) is not int or width < 2 or width % 2:
        raise ValueError("resize_width must be a positive even integer >= 2")
    height = max(1, round(frame.shape[0] * width / frame.shape[1]))
    resized = cv2.resize(frame, (width, height), interpolation=(
        cv2.INTER_AREA if width < frame.shape[1] else cv2.INTER_LINEAR))
    if height % 2:
        resized = cv2.copyMakeBorder(resized, 0, 1, 0, 0, cv2.BORDER_REPLICATE)
    return resized


class VideoSource:
    def __init__(self, *, video=None, camera=None, backend="auto", fps=None):
        if (video is None) == (camera is None):
            raise ValueError("Select exactly one video or camera")
        self.is_video = video is not None
        self.capture = (cv2.VideoCapture(str(Path(video))) if self.is_video
                        else open_camera(camera, backend))
        try:
            if not self.capture.isOpened():
                raise VideoIOError(f"Cannot open video: {video}")
            reported = self.capture.get(cv2.CAP_PROP_FPS)
            self.reported_fps = float(reported) if positive_fps(reported) else None
            if self.is_video:
                self.fps = self.reported_fps if self.reported_fps else fps
                if not positive_fps(self.fps):
                    raise VideoIOError("Video FPS unavailable; provide --fps with a positive value")
            else:
                # Camera FPS is a playback rate only; timestamps use monotonic time.
                self.fps = self.reported_fps or 30.0
            count = self.capture.get(cv2.CAP_PROP_FRAME_COUNT)
            self.expected_frames = int(count) if self.is_video and positive_fps(count) else None
            self.backend = self.capture.getBackendName()
            self.frame_idx = 0
            self.start_time = None
        except BaseException:
            self.capture.release()
            raise

    def read(self):
        ok, frame = self.capture.read()
        captured_at = time.monotonic() if not self.is_video else None
        if not ok or frame is None:
            if self.frame_idx == 0:
                raise VideoIOError("Cannot read the first frame")
            if not self.is_video:
                raise VideoIOError(f"Camera read failed at frame {self.frame_idx}")
            if self.expected_frames is not None and self.frame_idx < self.expected_frames:
                raise VideoIOError(f"Video ended early: {self.frame_idx}/{self.expected_frames} frames")
            return None
        if self.is_video:
            timestamp = self.frame_idx / self.fps
        else:
            if self.start_time is None:
                self.start_time = captured_at
            timestamp = captured_at - self.start_time
        item = self.frame_idx, timestamp, frame
        self.frame_idx += 1
        return item

    def release(self):
        self.capture.release()


def open_writer(path, codec, fps, size):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*codec), fps, size)
    if not writer.isOpened():
        writer.release()
        raise VideoIOError(f"Cannot open video writer: {path} ({codec})")
    return writer


def verify_video(path, expected_frames, size, fps):
    """Decode the closed output, not just its reported frame count."""
    capture = cv2.VideoCapture(str(path))
    count = 0
    try:
        if not capture.isOpened():
            raise VideoIOError(f"Cannot reopen output video: {path}")
        actual_fps = capture.get(cv2.CAP_PROP_FPS)
        if not positive_fps(actual_fps) or abs(actual_fps - fps) > max(0.01, fps * 0.001):
            raise VideoIOError(f"Output FPS mismatch: {actual_fps}, expected {fps}")
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            if (frame.shape[1], frame.shape[0]) != size:
                raise VideoIOError("Output frame dimensions changed")
            count += 1
        if count != expected_frames:
            raise VideoIOError(f"Output frame count mismatch: {count}, expected {expected_frames}")
        return count
    finally:
        capture.release()
