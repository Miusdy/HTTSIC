"""HTTSIC 唯一跟踪入口：CLI、生命周期、逐帧循环与结果落盘。

在上游 M1 诊断闭环基础上补齐 roadmap 4.2/4.5 的剩余契约：动作判定接入
（M2.1 的 MotionJudge）、``predictions.csv``/``run.json``/``events.csv``、
``--variant`` 与 R 重新框选。``raw_boxes.csv`` 与 ``m1_run.json`` 保留，
便于对照 M1 诊断输出。

控件绘制仍属 M2 的 widgets/overlay（徐文杰），本文件只用最小本地绘制，
``control_value`` 列在组件接入前留空。
"""

import argparse
from contextlib import ExitStack
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import subprocess
import sys
import time

import cv2

import result_io
from motion import MotionJudge, validate_motion_config
from tracking import TrackingError, bbox_valid, initialize_tracker, validate_roi
from video_io import VideoIOError, VideoSource, open_writer, positive_fps, resize_frame, verify_video


WINDOW = "HTTSIC - Q: quit, R: reselect ROI"
RAW_FIELDS = ("frame_idx", "timestamp_s", "tracker_ok", "bbox_valid", "x", "y", "w", "h", "area")

QUIT_KEYS = (ord("q"), ord("Q"), 27)
RESET_KEYS = (ord("r"), ord("R"))

# roadmap 4.3：baseline 只覆盖这两项，eval_warmup_s 与 improved 共用。
BASELINE_OVERRIDES = {"ema_alpha": 1.0, "confirm_s": 0.0}

# roadmap 4.2：正式实验的 student → task 对应关系。
FORMAL_STUDENT_TASK = {"lilei": "kcf", "xuwenjie": "csrt"}

# 摄像头写出的播放 FPS；真实动作时间以 predictions.csv 的 timestamp_s 为准。
CAMERA_WRITE_FPS = 30.0


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=(
        "HTTSIC KCF/CSRT tracking with motion states: predictions.csv, raw_boxes.csv, "
        "events.csv, run.json, m1_run.json and the annotated video."))
    parser.add_argument("--task", choices=("kcf", "csrt"), required=True)
    parser.add_argument("--student", choices=("lilei", "xuwenjie"), required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--camera", type=int)
    source.add_argument("--video", type=Path)
    parser.add_argument("--config", type=Path, help="Defaults to config/<task>.json")
    parser.add_argument("--out", type=Path, required=True, help="New or empty output directory")
    parser.add_argument("--roi", type=int, nargs=4, metavar=("X", "Y", "W", "H"),
                        help="ROI in resized, non-mirrored coordinates; otherwise select interactively")
    parser.add_argument("--no-display", action="store_true")
    parser.add_argument("--fps", type=float, help="Fallback only when video FPS metadata is invalid")
    parser.add_argument("--camera-backend", choices=("auto", "dshow", "msmf"), default=None)
    parser.add_argument("--eval", action="store_true",
                        help="Evaluation mode: video only, R reselection disabled")
    parser.add_argument("--variant", choices=("baseline", "improved"), default="improved",
                        help="baseline overrides only ema_alpha=1.0 and confirm_s=0.0")
    args = parser.parse_args(argv)
    if args.no_display and (args.video is None or args.roi is None):
        parser.error("--no-display requires --video and --roi")
    if args.camera is not None and args.camera < 0:
        parser.error("--camera must be nonnegative")
    if args.camera_backend is not None and args.camera is None:
        parser.error("--camera-backend is only valid with --camera")
    if args.fps is not None and (args.video is None or not positive_fps(args.fps)):
        parser.error("--fps requires --video and a finite positive value")
    if args.eval:
        if args.video is None:
            parser.error("--eval requires --video; camera runs cannot be scored")
        expected = FORMAL_STUDENT_TASK.get(args.student)
        if expected is not None and expected != args.task:
            parser.error(f"formal evaluation requires {args.student} -> {expected}, "
                         f"got --task {args.task}")
    return args


def load_config(task, path=None, variant="improved"):
    """在打开输入与输出之前校验完整配置；baseline 只覆盖两项并返回生效值。"""
    if task not in ("kcf", "csrt"):
        raise ValueError(f"Unknown task: {task}")
    if variant not in ("baseline", "improved"):
        raise ValueError(f"Unknown variant: {variant}")
    path = path or Path(__file__).resolve().parent / "config" / f"{task}.json"
    with Path(path).open(encoding="utf-8") as stream:
        config = json.load(stream)
    if not isinstance(config, dict):
        raise ValueError("Configuration must be a JSON object")
    expected = {"resize_width", "mirror", "window_s", "ema_alpha", "confirm_s",
                "eval_warmup_s", "dx_threshold", "area_ratio_threshold",
                "slider_speed", "radius_speed", "video_codec", "video_extension"}
    missing, unknown = expected - config.keys(), config.keys() - expected
    if missing or unknown:
        raise ValueError(f"Invalid configuration fields: missing={sorted(missing)}, "
                         f"unknown={sorted(unknown)}")
    if config.get("mirror") is not False:
        raise ValueError("Only mirror=false is supported")
    width = config.get("resize_width")
    if type(width) is not int or width < 2 or width % 2:
        raise ValueError("resize_width must be an even integer >= 2")
    if (config.get("video_codec"), config.get("video_extension")) not in (
            ("mp4v", ".mp4"), ("MJPG", ".avi")):
        raise ValueError("Use video_codec/video_extension mp4v/.mp4 or MJPG/.avi")
    for name in ("slider_speed", "radius_speed"):
        value = config[name]
        if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name} must be a finite positive number (not a boolean)")
    effective = dict(config)
    if variant == "baseline":
        effective.update(BASELINE_OVERRIDES)
    # 用生效值校验，baseline 的 alpha=1.0、confirm_s=0.0 也必须是合法组合。
    validate_motion_config(effective)
    return effective


def code_commit():
    """当前代码 commit；取不到写 None，不猜测。"""
    try:
        finished = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=str(Path(__file__).resolve().parent),
            capture_output=True, text=True, timeout=5, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if finished.returncode != 0:
        return None
    return finished.stdout.strip() or None


def draw_diagnostic(canvas, observed, state, task, index):
    """在副本上绘制框与状态文字；返回值不修改输入帧。

    这是 M2 overlay（徐文杰）接入前的最小实现，不能当作完整叠加层。
    """
    if observed is not None:
        x, y, w, h = (round(v) for v in observed)
        colour = (0, 165, 255) if state in ("UNKNOWN", "LOST") else (0, 255, 0)
        cv2.rectangle(canvas, (x, y), (x + w, y + h), colour, 2)
    label = "INIT" if index == 0 else state
    cv2.putText(canvas, f"{task.upper()} {label} | Q: quit  R: reselect",
                (12, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 1)
    return canvas


def run(args):
    config = load_config(args.task, args.config, args.variant)
    output = result_io.prepare_output_dir(args.out)
    judge = MotionJudge(args.task, config)

    report = {
        "stage": "M2.3", "purpose": "tracking_with_motion_state",
        "student": args.student, "task": args.task, "variant": args.variant,
        "config": config,
        "input_path": str(args.video) if args.video is not None else None,
        "camera_index": args.camera, "initial_roi": None,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "processed_frames": 0, "status": "failed", "stop_reason": "exception",
        "decoded_output_frames": None, "code_commit": code_commit(),
    }
    video_path = output / ("annotated" + config["video_extension"])
    size = None
    try:
        with ExitStack() as stack:
            source = VideoSource(video=args.video, camera=args.camera,
                                 backend=args.camera_backend or "auto", fps=args.fps)
            stack.callback(source.release)
            write_fps = source.fps if source.is_video else CAMERA_WRITE_FPS
            report.update(source_fps=source.fps, reported_fps=source.reported_fps,
                          source_frame_count=source.expected_frames, backend=source.backend,
                          write_fps=write_fps, codec=config["video_codec"])
            item = source.read()
            frame = resize_frame(item[2], config["resize_width"])
            size = (frame.shape[1], frame.shape[0])
            report["output_size"] = size
            if not args.no_display:
                stack.callback(cv2.destroyAllWindows)

            # events.csv 在交互式 ROI 之前建立：初始选区被取消时也要留下空表头，
            # 满足“零事件保留表头”的约定。
            events = stack.enter_context(result_io.EventWriter(output / "events.csv"))

            roi = args.roi
            if roi is None:
                selected = cv2.selectROI(WINDOW, frame, showCrosshair=True, fromCenter=False)
                if selected[2] == 0 or selected[3] == 0:
                    report.update(status="interrupted", stop_reason="roi_cancelled")
                    return report
                roi = [int(v) for v in selected]
            roi = validate_roi(roi, frame.shape)
            tracker = initialize_tracker(args.task, frame, roi)
            report["initial_roi"] = roi

            writer = open_writer(video_path, config["video_codec"], write_fps, size)
            stack.callback(writer.release)
            raw_stream = stack.enter_context((output / "raw_boxes.csv").open(
                "w", encoding="utf-8-sig", newline=""))
            raw_trace = csv.DictWriter(raw_stream, fieldnames=RAW_FIELDS)
            raw_trace.writeheader()

            predictions = stack.enter_context(
                result_io.PredictionWriter(output / "predictions.csv"))

            end_status, reason = "failed", "exception"
            while item is not None:
                index, timestamp, _ = item
                if (frame.shape[1], frame.shape[0]) != size:
                    raise VideoIOError("Input frame dimensions changed")

                update_started = time.perf_counter()
                if index == 0:
                    # 首帧已用于 init：播种历史、tracker_ok 留空、状态强制 UNKNOWN。
                    ok, box = None, roi
                    judge.update(tuple(float(v) for v in roi), timestamp, size[0])
                    state, feature = "UNKNOWN", None
                    processing_ms = None
                else:
                    ok, box = tracker.update(frame)
                    ok = bool(ok)
                    if ok and bbox_valid(box):
                        verdict = judge.update(box, timestamp, size[0])
                        state, feature = verdict["state"], verdict["feature"]
                    else:
                        # 跟踪无效：清空历史，框与特征留空，控件冻结。
                        judge.reset()
                        state, feature = "LOST", None
                    processing_ms = (time.perf_counter() - update_started) * 1000.0

                # 与上游 M1 一致：跟踪器报失败时即使框数值合法也不落坐标。
                observed = box if (ok is not False and bbox_valid(box)) else None
                row = dict(frame_idx=index, timestamp_s=timestamp,
                           tracker_ok=None if ok is None else int(ok),
                           bbox_valid=int(bbox_valid(box)))
                if observed is not None:
                    row.update(zip(("x", "y", "w", "h"), map(float, observed)))
                    row["area"] = float(observed[2] * observed[3])
                raw_trace.writerow(row)

                predictions.write(
                    frame_idx=index, timestamp_s=timestamp, tracker_ok=ok,
                    # bbox_valid 只表示框本身的几何有效性，与 raw_boxes.csv 同义；
                    # API 成功状态由 tracker_ok 单独表达。坐标是否落盘取决于
                    # observed（tracker_ok 为假时即便框合法也留空）。
                    bbox_valid=bbox_valid(box), bbox=observed,
                    feature=feature, state=state,
                    # 控件属 M2 的 widgets（徐文杰），接入前留空。
                    control_value=None, processing_ms=processing_ms)

                canvas = draw_diagnostic(frame.copy(), observed, state, args.task, index)
                writer.write(canvas)
                report["processed_frames"] += 1

                if not args.no_display:
                    cv2.imshow(WINDOW, canvas)
                    # 回放节奏不决定源时间戳。
                    delay = max(1, min(1000, round(1000 / write_fps))) if source.is_video else 1
                    key = cv2.waitKey(delay) & 0xFF
                    closed = cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1
                    if key in QUIT_KEYS or closed:
                        events.write(frame_idx=index, timestamp_s=timestamp, event="quit")
                        end_status = "interrupted" if source.is_video else "completed"
                        reason = "window_closed" if closed else "quit"
                        break
                    if key in RESET_KEYS and not args.eval:
                        selected = cv2.selectROI(WINDOW, frame, showCrosshair=True,
                                                 fromCenter=False)
                        if selected[2] == 0 or selected[3] == 0:
                            # 取消：保留旧跟踪器与控件值，重置历史。
                            judge.reset()
                            events.write(frame_idx=index, timestamp_s=timestamp,
                                         event="reset_cancelled")
                        else:
                            new_roi = validate_roi([int(v) for v in selected], frame.shape)
                            tracker = initialize_tracker(args.task, frame, new_roi)
                            judge.reset()
                            events.write(frame_idx=index, timestamp_s=timestamp,
                                         event="reset", roi=new_roi)

                item = source.read()
                if item is not None:
                    frame = resize_frame(item[2], config["resize_width"])
            else:
                end_status, reason = "completed", "eof"

        report["decoded_output_frames"] = verify_video(
            video_path, report["processed_frames"], size, write_fps)
        report.update(status=end_status, stop_reason=reason)
        return report
    except KeyboardInterrupt:
        report.update(status="interrupted", stop_reason="keyboard_interrupt")
        raise
    finally:
        result_io.write_json(output / "run.json", result_io.build_run_metadata(
            student=args.student, task=args.task, variant=args.variant,
            input_info={"kind": "video" if args.video is not None else "camera",
                        "path": None if args.video is None else Path(args.video).as_posix(),
                        "camera_index": args.camera, "backend": report.get("backend")},
            clean_id=None if args.video is None else Path(args.video).stem,
            config=config, initial_roi=report.get("initial_roi"), output_size=size,
            source_fps=report.get("source_fps"), write_fps=report.get("write_fps"),
            codec=config["video_codec"], code_commit=report.get("code_commit"),
            started_at=report["started_at"],
            processed_frames=report["processed_frames"],
            decoded_frames=report.get("decoded_output_frames"),
            status=report["status"], stop_reason=report["stop_reason"]))
        result_io.write_json(output / "m1_run.json", report)


def main(argv=None):
    args = parse_args(argv)
    try:
        report = run(args)
    except (OSError, ValueError, VideoIOError, TrackingError, result_io.ResultError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Interrupted by keyboard", file=sys.stderr)
        return 130
    print(json.dumps(report, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
