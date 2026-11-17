"""M3 结果契约：run.json、predictions.csv、events.csv 的落盘与读回。

roadmap 4.5 的字段在此实现。与 M1 的 ``raw_boxes.csv`` 区别如下：

- ``raw_boxes.csv`` 是 M1 原始框诊断，字段止于框与面积；
- ``predictions.csv`` 追加 ``feature``、``state``、``control_value``、``processing_ms``，
  是动作判定的逐帧记录，可交给 M5 的 evaluate。

可信度约定（AGENTS.md）：CSV 用 ``utf-8-sig``、``newline=""``；无效观测留空，
不用 0 伪造；JSON 不可计算值写 ``null``，禁止 ``NaN``。
"""

import csv
import json
import math
import platform
import sys
from pathlib import Path


PREDICTION_FIELDS = (
    "frame_idx", "timestamp_s", "tracker_ok", "bbox_valid",
    "x", "y", "w", "h", "feature", "state", "control_value", "processing_ms",
)

EVENT_FIELDS = ("frame_idx", "timestamp_s", "event", "roi_x", "roi_y", "roi_w", "roi_h")

EVENT_NAMES = ("reset", "reset_cancelled", "quit")

SCHEMA_VERSION = 1


class ResultError(ValueError):
    """结果目录冲突或结果写入失败。

    继承 ``ValueError`` 是为了沿用上游 M1 的异常契约：上游对输出目录冲突
    抛出 ``ValueError``，调用方与测试都按此捕获。改成 ``RuntimeError`` 会
    让既有用法静默失效。
    """


def prepare_output_dir(path) -> Path:
    """新目录或空目录；已有内容一律拒绝覆盖，且不改动其内容。"""
    out = Path(path)
    if out.exists():
        if not out.is_dir():
            raise ResultError(f"Output path is not a directory: {out}")
        if any(out.iterdir()):
            raise ResultError(f"Output must be a new or empty directory: {out}")
    else:
        out.mkdir(parents=True, exist_ok=False)
    return out


def _finite_or_none(value):
    """把非有限浮点与不可表示值统一归成 ``None``。"""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    return value


def _clean(payload):
    if isinstance(payload, dict):
        return {str(key): _clean(value) for key, value in payload.items()}
    if isinstance(payload, (list, tuple)):
        return [_clean(value) for value in payload]
    if isinstance(payload, Path):
        return payload.as_posix()
    return _finite_or_none(payload)


def write_json(path, payload) -> None:
    """UTF-8 JSON；``allow_nan=False`` 兜底，任何 NaN 都会在落盘前被换成 null。"""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(_clean(payload), ensure_ascii=False, indent=2, allow_nan=False)
    target.write_text(text + "\n", encoding="utf-8")


def _cell(value) -> str:
    """单元格文本：None 写空，整数不带小数点，浮点保双精度往返精度。

    浮点不能用 ``%.6f`` 之类截断：``feature`` 在阈值附近、``timestamp_s``
    在预热边界上，截断会改变评估时的帧集合与分类结果。``repr`` 给出的是
    最短往返表示，读回后与原值完全相等。
    """
    if value is None:
        return ""
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            return ""
        return repr(value)
    return str(value)


class PredictionWriter:
    """``predictions.csv``：所有成功处理的帧一帧一行，含首帧与失败帧。"""

    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._stream = self.path.open("w", encoding="utf-8-sig", newline="")
        self._writer = csv.DictWriter(self._stream, fieldnames=PREDICTION_FIELDS)
        self._writer.writeheader()
        self.rows = 0
        self.last_frame_idx = None

    def write(self, *, frame_idx, timestamp_s, tracker_ok, bbox_valid, bbox,
              feature, state, control_value=None, processing_ms=None) -> None:
        if bbox_valid and bbox is not None:
            x, y, w, h = (float(v) for v in tuple(bbox)[:4])
        else:
            # 无效观测的坐标留空，不写 0。
            x = y = w = h = None
        self._writer.writerow({
            "frame_idx": frame_idx,
            "timestamp_s": _cell(float(timestamp_s)),
            "tracker_ok": _cell(tracker_ok),
            "bbox_valid": 1 if bbox_valid else 0,
            "x": _cell(x), "y": _cell(y), "w": _cell(w), "h": _cell(h),
            "feature": _cell(feature),
            "state": state,
            "control_value": _cell(control_value),
            "processing_ms": _cell(processing_ms),
        })
        self.rows += 1
        self.last_frame_idx = frame_idx

    def close(self) -> None:
        if not self._stream.closed:
            self._stream.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        self.close()


class EventWriter:
    """``events.csv``：重选框与退出事件；零事件也保留表头。"""

    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._stream = self.path.open("w", encoding="utf-8-sig", newline="")
        self._writer = csv.DictWriter(self._stream, fieldnames=EVENT_FIELDS)
        self._writer.writeheader()
        self.rows = 0

    def write(self, *, frame_idx, timestamp_s, event, roi=None) -> None:
        if event not in EVENT_NAMES:
            raise ResultError(f"Unknown event {event!r}; expected one of {EVENT_NAMES}")
        rx, ry, rw, rh = roi if roi is not None else (None, None, None, None)
        self._writer.writerow({
            "frame_idx": frame_idx,
            "timestamp_s": _cell(float(timestamp_s)),
            "event": event,
            "roi_x": _cell(rx), "roi_y": _cell(ry),
            "roi_w": _cell(rw), "roi_h": _cell(rh),
        })
        self.rows += 1

    def close(self) -> None:
        if not self._stream.closed:
            self._stream.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        self.close()


def read_predictions(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def read_events(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def runtime_versions() -> dict:
    """Python / OpenCV / NumPy 版本与平台描述，供 ``run.json`` 记录。"""
    import cv2
    import numpy

    return {
        "python": sys.version.split()[0],
        "opencv": getattr(cv2, "__version__", None),
        "numpy": getattr(numpy, "__version__", None),
        "platform": platform.platform(),
        "machine": platform.machine(),
    }


def build_run_metadata(*, student, task, variant, input_info, clean_id, config,
                       initial_roi, output_size, source_fps, write_fps, codec,
                       code_commit, started_at, processed_frames, decoded_frames,
                       status, stop_reason) -> dict:
    """roadmap 4.5 的 ``run.json``。未知项写 null，不预填猜测值。"""
    return {
        "schema_version": SCHEMA_VERSION,
        "student": student,
        "task": task,
        "variant": variant,
        "input_path": input_info.get("path"),
        "camera_index": input_info.get("camera_index"),
        "input_kind": input_info.get("kind"),
        "camera_backend": input_info.get("backend"),
        "clean_id": clean_id,
        "config": dict(config),
        "initial_roi": list(initial_roi) if initial_roi is not None else None,
        "output_width": output_size[0] if output_size else None,
        "output_height": output_size[1] if output_size else None,
        "source_fps": source_fps,
        "write_fps": write_fps,
        "video_codec": codec,
        "versions": runtime_versions(),
        "started_at": started_at,
        "processed_frames": processed_frames,
        "decoded_output_frames": decoded_frames,
        "status": status,
        "stop_reason": stop_reason,
        "code_commit": code_commit,
    }
