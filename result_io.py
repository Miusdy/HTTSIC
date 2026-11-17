"""M3 result storage. Callers supply observations and already-rendered frames.

This module does not track, classify, update controls or draw. Diagnostic runs
explicitly mark missing control integration and cannot represent formal results.
"""

from contextlib import ExitStack
from copy import deepcopy
import csv
from datetime import datetime, timezone
import json
import math
from numbers import Real
from pathlib import Path
import platform
import subprocess

import cv2
import numpy as np

from video_io import open_writer, positive_fps, verify_video


PREDICTION_FIELDS = (
    "frame_idx", "timestamp_s", "tracker_ok", "bbox_valid", "x", "y", "w", "h",
    "feature", "state", "control_value", "processing_ms",
)
EVENT_FIELDS = ("frame_idx", "timestamp_s", "event", "roi_x", "roi_y", "roi_w", "roi_h")


def _number(value):
    return isinstance(value, Real) and not isinstance(value, bool) and math.isfinite(value)


def _json_value(value):
    """Copy JSON data, replacing unavailable numeric values with JSON null."""
    if isinstance(value, dict):
        return {key: _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    if isinstance(value, Real) and not isinstance(value, (bool, int)):
        return float(value) if math.isfinite(value) else None
    return value


def make_run_metadata(*, student, task, config, video=None, camera=None):
    """Capture the effective config and local versions before opening the input.

    ROI, source/output dimensions and FPS start as null until known. A commit
    identifies HEAD only; code_dirty records whether this checkout has changes.
    """
    if student not in ("lilei", "xuwenjie") or task not in ("kcf", "csrt"):
        raise ValueError("Unknown student or task")
    if (video is None) == (camera is None):
        raise ValueError("Select exactly one video or camera")
    root = Path(__file__).resolve().parent
    commit = dirty = None
    if (root / ".git").exists():
        try:
            revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root,
                                      capture_output=True, text=True, timeout=5)
            status = subprocess.run(["git", "status", "--porcelain"], cwd=root,
                                    capture_output=True, text=True, timeout=5)
            if revision.returncode == 0:
                commit = revision.stdout.strip() or None
            if status.returncode == 0:
                dirty = bool(status.stdout.strip())
        except (OSError, subprocess.TimeoutExpired):
            pass  # Git is optional metadata; absence is represented by null.
    return {
        "schema_version": 1, "student": student, "task": task,
        "input_path": str(video) if video is not None else None,
        "camera_index": camera, "clean_id": Path(video).stem if video is not None else None,
        "config": deepcopy(config), "initial_roi": None, "output_size": None,
        "source_fps": None, "write_fps": None, "codec": None,
        "python_version": platform.python_version(), "opencv_version": cv2.__version__,
        "numpy_version": np.__version__, "windows_version": platform.platform(),
        "cpu": platform.processor() or None, "code_commit": commit, "code_dirty": dirty,
        "started_at": datetime.now(timezone.utc).isoformat(),
    }


class ResultWriter:
    """Use as a context manager; explicitly finish with the observed stop reason.

    Fill report['initial_roi'] and report['source_fps'] after initialization;
    open_video(size, fps) persists these fields with the actual output settings.
    write_frame pairs
    one complete prediction row with one BGR uint8 canvas. finish closes files
    and decodes the video before accepting a completed status. Exceptions are
    never suppressed. Cancellation before the first frame leaves header-only
    CSV files and no fabricated video. No CLI is needed for this library module.
    """

    def __init__(self, output, metadata):
        self.output = Path(output)
        self.report = deepcopy(metadata)
        self._diagnostic = self.report.get("output_profile") == "motion_diagnostic"
        if self._diagnostic and (self.report.get("control_available") is not False
                                 or self.report.get("evaluation_eligible") is not False):
            raise ValueError("Motion diagnostics require unavailable controls and evaluation_eligible=false")
        if self.report.get("task") not in ("kcf", "csrt"):
            raise ValueError("Unknown task")
        if (self.report.get("input_path") is None) == (self.report.get("camera_index") is None):
            raise ValueError("Select exactly one video or camera")
        config = self.report["config"]
        if (config["video_codec"], config["video_extension"]) not in (
                ("mp4v", ".mp4"), ("MJPG", ".avi")):
            raise ValueError("Use mp4v/.mp4 or MJPG/.avi")
        self.report.update(processed_frames=0, status="running", stop_reason=None,
                           decoded_output_frames=None, finished_at=None, error_type=None,
                           error_message=None, failure_phase=None)
        self.video_path = self.output / ("annotated" + config["video_extension"])
        self._stack = ExitStack()
        self._writer = None
        self._active = False
        self._closed = False
        self._timestamp = None

    def _save(self):
        # Serialize first so invalid objects cannot truncate the previous report.
        payload = json.dumps(_json_value(self.report), ensure_ascii=False, indent=2, allow_nan=False)
        temporary = self.output / "run.json.tmp"
        temporary.write_text(payload + "\n", encoding="utf-8")
        temporary.replace(self.output / "run.json")

    def _record_exception(self, exc, reason):
        self.report.update(status="interrupted" if isinstance(exc, KeyboardInterrupt) else "failed",
                           stop_reason="keyboard_interrupt" if isinstance(exc, KeyboardInterrupt) else reason,
                           error_type=type(exc).__name__, error_message=str(exc),
                           failure_phase=self.report.get("phase"))

    def _save_terminal(self):
        self.report.update(finished_at=datetime.now(timezone.utc).isoformat(), phase="finished")
        self._save()

    def __enter__(self):
        if self._active or self._closed:
            raise ValueError("ResultWriter cannot be reused")
        if self.output.exists() and (not self.output.is_dir() or any(self.output.iterdir())):
            raise ValueError(f"Output must be a new or empty directory: {self.output}")
        self.output.mkdir(parents=True, exist_ok=True)
        try:
            self._save()
            prediction_stream = self._stack.enter_context((self.output / "predictions.csv").open(
                "x", encoding="utf-8-sig", newline=""))
            event_stream = self._stack.enter_context((self.output / "events.csv").open(
                "x", encoding="utf-8-sig", newline=""))
            self._predictions = csv.DictWriter(prediction_stream, fieldnames=PREDICTION_FIELDS)
            self._events = csv.DictWriter(event_stream, fieldnames=EVENT_FIELDS)
            self._predictions.writeheader()
            self._events.writeheader()
            self._active = True
            return self
        except BaseException as exc:
            self._stack.close()
            self._closed = True
            self._record_exception(exc, "output_open_failed")
            self._save_terminal()
            raise

    def _require_active(self):
        if not self._active or self._closed:
            raise ValueError("ResultWriter is not active")

    def open_video(self, size, fps):
        self._require_active()
        if self._writer is not None:
            raise ValueError("Video writer already opened")
        if (len(size) != 2 or any(type(v) is not int or v < 2 or v % 2 for v in size)
                or not positive_fps(fps)):
            raise ValueError("Video requires even positive dimensions and finite positive FPS")
        self._size, self._fps = tuple(size), fps
        self._writer = open_writer(self.video_path, self.report["config"]["video_codec"], fps, size)
        self._stack.callback(self._writer.release)
        self.report.update(output_size=list(size), write_fps=fps,
                           codec=self.report["config"]["video_codec"])
        self._save()

    def write_frame(self, row, canvas):
        self._require_active()
        if self._writer is None:
            raise ValueError("Open the video writer before writing frames")
        if set(row) != set(PREDICTION_FIELDS):
            raise ValueError("Prediction fields must match the schema")
        index, timestamp = row["frame_idx"], row["timestamp_s"]
        if type(index) is not int or index != self.report["processed_frames"]:
            raise ValueError("Frame indices must be continuous from zero")
        if not _number(timestamp) or timestamp < 0 or (
                self._timestamp is not None and timestamp < self._timestamp):
            raise ValueError("Timestamps must be finite, nonnegative and nondecreasing")
        states = {"STILL", "UNKNOWN", "LOST"} | (
            {"LEFT", "RIGHT"} if self.report["task"] == "kcf" else {"APPROACH", "AWAY"})
        if row["state"] not in states:
            raise ValueError("Invalid state for task")
        if (type(row["bbox_valid"]) not in (bool, int) or row["bbox_valid"] not in (0, 1)
                or (row["tracker_ok"] is not None and (
                    type(row["tracker_ok"]) not in (bool, int) or row["tracker_ok"] not in (0, 1)))):
            raise ValueError("Invalid tracker/bbox flags")
        if index == 0:
            if (row["tracker_ok"] is not None or row["bbox_valid"] != 1
                    or row["state"] != "UNKNOWN" or row["processing_ms"] is not None):
                raise ValueError("Invalid initialization row")
        elif row["tracker_ok"] is None:
            raise ValueError("Only the initialization row may omit tracker_ok")
        lost = row["tracker_ok"] == 0 or row["bbox_valid"] == 0
        box = [row[key] for key in ("x", "y", "w", "h")]
        if lost:
            if row["state"] != "LOST" or any(value is not None for value in box):
                raise ValueError("Lost observations require LOST and empty bbox")
        elif row["state"] == "LOST" or not all(_number(v) for v in box) or min(box[2:]) <= 0:
            raise ValueError("Valid observations require a finite positive bbox")
        if row["state"] in ("UNKNOWN", "LOST"):
            if row["feature"] is not None:
                raise ValueError("UNKNOWN/LOST require an empty feature")
        elif not _number(row["feature"]):
            raise ValueError("Ready states require a finite feature")
        if self._diagnostic:
            if row["control_value"] is not None:
                raise ValueError("Motion diagnostics must leave unavailable control_value empty")
        elif not _number(row["control_value"]):
            raise ValueError("Provide the actual finite control value")
        if index and (not _number(row["processing_ms"]) or row["processing_ms"] < 0):
            raise ValueError("Provide finite nonnegative processing_ms after initialization")
        if canvas.shape != (self._size[1], self._size[0], 3) or canvas.dtype != np.uint8:
            raise ValueError("Canvas must match output size and BGR uint8 format")
        serialized = dict(row)
        serialized["bbox_valid"] = int(row["bbox_valid"])
        serialized["tracker_ok"] = None if row["tracker_ok"] is None else int(row["tracker_ok"])
        self._writer.write(canvas)
        self._predictions.writerow(serialized)
        self.report["processed_frames"] += 1
        self._timestamp = timestamp

    def write_event(self, frame_idx, timestamp_s, event, roi=None):
        self._require_active()
        if (type(frame_idx) is not int or not 0 <= frame_idx < self.report["processed_frames"]
                or not _number(timestamp_s) or timestamp_s < 0):
            raise ValueError("Events must refer to a processed frame and valid timestamp")
        if event not in ("reset", "reset_cancelled", "quit"):
            raise ValueError("Unknown event")
        if event == "reset":
            if roi is None or len(roi) != 4 or not all(_number(v) for v in roi) or min(roi[2:]) <= 0:
                raise ValueError("Reset requires a valid ROI")
        elif roi is not None:
            raise ValueError("Only reset includes a new ROI")
        row = dict(frame_idx=frame_idx, timestamp_s=timestamp_s, event=event)
        if roi is not None:
            row.update(zip(EVENT_FIELDS[3:], roi))
        self._events.writerow(row)

    def finish(self, status, stop_reason):
        self._require_active()
        if status not in ("completed", "interrupted", "failed") or not stop_reason:
            raise ValueError("Provide a terminal status and stop reason")
        if status == "completed" and (not self.report["processed_frames"] or (
                self.report["input_path"] is not None and stop_reason != "eof")):
            raise ValueError("Completed video requires processed frames and natural EOF")
        try:
            self._stack.close()
            if self.report["processed_frames"]:
                self.report["decoded_output_frames"] = verify_video(
                    self.video_path, self.report["processed_frames"], self._size, self._fps)
            self.report.update(status=status, stop_reason=stop_reason)
        except BaseException as exc:
            self._record_exception(exc, "output_finalize_failed")
            raise
        finally:
            self._closed = True
            self._save_terminal()

    def __exit__(self, exc_type, exc, traceback):
        if not self._closed:
            try:
                self._stack.close()
            finally:
                self._closed = True
                if exc is None:
                    self.report.update(status="interrupted", stop_reason="not_finalized")
                else:
                    self._record_exception(exc, "exception")
                self._save_terminal()
        return False
