"""M1 tracking entry point. Raw box traces are not motion predictions or experiments."""

import argparse
from contextlib import ExitStack
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys

import cv2

from motion import validate_motion_config
from tracking import TrackingError, bbox_valid, initialize_tracker, validate_roi
from video_io import VideoIOError, VideoSource, open_writer, positive_fps, resize_frame, verify_video


WINDOW = "HTTSIC M1 - Q: quit"
RAW_FIELDS = ("frame_idx", "timestamp_s", "tracker_ok", "bbox_valid", "x", "y", "w", "h", "area")


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=(
        "M1 KCF/CSRT tracking: raw_boxes.csv, tracked video and m1_run.json. "
        "Motion/control integration and formal evaluation outputs are pending M2/M3."))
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
    parser.add_argument("--eval", action="store_true", help="Reserved; formal evaluation requires M2/M3")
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
        parser.error("M1 raw traces cannot be formally evaluated; --eval requires M2/M3")
    return args


def load_config(task, path=None):
    """Load the complete roadmap configuration before opening inputs or outputs."""
    if task not in ("kcf", "csrt"):
        raise ValueError(f"Unknown task: {task}")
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
        raise ValueError(f"Invalid configuration fields: missing={sorted(missing)}, unknown={sorted(unknown)}")
    if config.get("mirror") is not False:
        raise ValueError("Only mirror=false is supported")
    width = config.get("resize_width")
    if type(width) is not int or width < 2 or width % 2:
        raise ValueError("resize_width must be an even integer >= 2")
    if (config.get("video_codec"), config.get("video_extension")) not in (
            ("mp4v", ".mp4"), ("MJPG", ".avi")):
        raise ValueError("Use video_codec/video_extension mp4v/.mp4 or MJPG/.avi")
    validate_motion_config(config)
    for name in ("slider_speed", "radius_speed"):
        value = config[name]
        if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name} must be a finite positive number (not a boolean)")
    return config


def run(args):
    config = load_config(args.task, args.config)
    output = args.out
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError(f"Output must be a new or empty directory: {output}")
    output.mkdir(parents=True, exist_ok=True)
    report = {
        "stage": "M1", "purpose": "raw_tracking_diagnostic_not_formal_evaluation",
        "student": args.student, "task": args.task, "config": config,
        "input_path": str(args.video) if args.video is not None else None,
        "camera_index": args.camera, "initial_roi": None,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "processed_frames": 0, "status": "failed", "stop_reason": "exception",
        "decoded_output_frames": None,
    }
    video_path = output / ("tracked" + config["video_extension"])
    try:
        with ExitStack() as stack:
            source = VideoSource(video=args.video, camera=args.camera,
                                 backend=args.camera_backend or "auto", fps=args.fps)
            stack.callback(source.release)
            report.update(source_fps=source.fps, reported_fps=source.reported_fps,
                          source_frame_count=source.expected_frames, backend=source.backend,
                          write_fps=source.fps, codec=config["video_codec"])
            item = source.read()
            frame = resize_frame(item[2], config["resize_width"])
            size = (frame.shape[1], frame.shape[0])
            report["output_size"] = size
            if not args.no_display:
                stack.callback(cv2.destroyAllWindows)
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
            writer = open_writer(video_path, config["video_codec"], source.fps, size)
            stack.callback(writer.release)
            stream = stack.enter_context((output / "raw_boxes.csv").open(
                "w", encoding="utf-8-sig", newline=""))
            trace = csv.DictWriter(stream, fieldnames=RAW_FIELDS)
            trace.writeheader()
            end_status, reason = "failed", "exception"
            while item is not None:
                index, timestamp, _ = item
                if (frame.shape[1], frame.shape[0]) != size:
                    raise VideoIOError("Input frame dimensions changed")
                if index == 0:
                    ok, box, valid = None, roi, True
                else:
                    ok, box = tracker.update(frame)
                    ok, valid = bool(ok), bbox_valid(box)
                observed = box if (ok is not False and valid) else None
                row = dict(frame_idx=index, timestamp_s=timestamp,
                           tracker_ok=None if ok is None else int(ok), bbox_valid=int(valid))
                if observed is not None:
                    row.update(zip(("x", "y", "w", "h"), map(float, observed)))
                    row["area"] = float(observed[2] * observed[3])
                # M1 diagnostic rectangle only. M2's full overlay remains X's module.
                canvas = frame.copy()
                label = "INIT" if index == 0 else ("TRACKING" if observed is not None else "LOST")
                if observed is not None:
                    x, y, w, h = (round(v) for v in observed)
                    cv2.rectangle(canvas, (x, y), (x + w, y + h), (0, 255, 0), 2)
                cv2.putText(canvas, f"M1 {args.task.upper()} {label} | Q: quit", (12, 25),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 1)
                trace.writerow(row)
                writer.write(canvas)
                report["processed_frames"] += 1
                if not args.no_display:
                    cv2.imshow(WINDOW, canvas)
                    # Playback pacing never determines source timestamps.
                    delay = max(1, min(1000, round(1000 / source.fps))) if source.is_video else 1
                    key = cv2.waitKey(delay) & 0xFF
                    closed = cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1
                    if key in (ord("q"), ord("Q"), 27) or closed:
                        end_status = "interrupted" if source.is_video else "completed"
                        reason = "window_closed" if closed else "quit"
                        break
                item = source.read()
                if item is not None:
                    frame = resize_frame(item[2], config["resize_width"])
            else:
                end_status, reason = "completed", "eof"
        report["decoded_output_frames"] = verify_video(
            video_path, report["processed_frames"], size, source.fps)
        report.update(status=end_status, stop_reason=reason)
        return report
    except KeyboardInterrupt:
        report.update(status="interrupted", stop_reason="keyboard_interrupt")
        raise
    finally:
        with (output / "m1_run.json").open("w", encoding="utf-8") as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")


def main(argv=None):
    args = parse_args(argv)
    try:
        report = run(args)
    except (OSError, ValueError, VideoIOError, TrackingError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Interrupted by keyboard", file=sys.stderr)
        return 130
    print(json.dumps(report, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
