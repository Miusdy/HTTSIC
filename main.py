"""Tracking, motion and control entry point.

The motion state drives a virtual control (KCF slider, CSRT circle); the tracker
box, the state text and the control are drawn through ``overlay`` and ``widgets``.
"""

import argparse
from contextlib import ExitStack
import json
import math
from pathlib import Path
import sys
from time import perf_counter

import cv2

import overlay
import widgets
from motion import MotionJudge, validate_motion_config
from result_io import ResultWriter, make_run_metadata
from tracking import TrackingError, bbox_valid, initialize_tracker, validate_roi
from video_io import VideoIOError, VideoSource, positive_fps, resize_frame


WINDOW = "HTTSIC - Q: quit, R: reselect"


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=(
        "KCF/CSRT tracking with motion state and a virtual control: "
        "predictions.csv, events.csv, run.json and annotated video. "
        "R reselects the ROI in display mode."))
    parser.add_argument("--task", choices=("kcf", "csrt"), required=True)
    parser.add_argument("--student", choices=("lilei", "xuwenjie"), required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--camera", type=int)
    source.add_argument("--video", type=Path)
    parser.add_argument("--config", type=Path, help="Defaults to config/<task>.json")
    parser.add_argument("--variant", choices=("baseline", "improved"), default="improved")
    parser.add_argument("--out", type=Path, required=True, help="New or empty output directory")
    parser.add_argument("--roi", type=int, nargs=4, metavar=("X", "Y", "W", "H"),
                        help="ROI in resized, non-mirrored coordinates; otherwise select interactively")
    parser.add_argument("--no-display", action="store_true")
    parser.add_argument("--fps", type=float, help="Fallback only when video FPS metadata is invalid")
    parser.add_argument("--camera-backend", choices=("auto", "dshow", "msmf"), default=None)
    parser.add_argument("--eval", action="store_true",
                        help="Video-only evaluation mode; disables R reselection")
    args = parser.parse_args(argv)
    if args.no_display and (args.video is None or args.roi is None):
        parser.error("--no-display requires --video and --roi")
    if args.camera is not None and args.camera < 0:
        parser.error("--camera must be nonnegative")
    if args.camera_backend is not None and args.camera is None:
        parser.error("--camera-backend is only valid with --camera")
    if args.fps is not None and (args.video is None or not positive_fps(args.fps)):
        parser.error("--fps requires --video and a finite positive value")
    if args.eval and args.video is None:
        parser.error("--eval requires --video")
    return args


def load_config(task, path=None, variant="improved"):
    """Load the complete roadmap configuration before opening inputs or outputs."""
    if task not in ("kcf", "csrt"):
        raise ValueError(f"Unknown task: {task}")
    path = path or Path(__file__).resolve().parent / "config" / f"{task}.json"
    with Path(path).open(encoding="utf-8") as stream:
        config = json.load(stream)
    return variant_config(config, variant)


def variant_config(config, variant="improved"):
    """Validate the improved source, then derive an independent effective snapshot.

    Validate before baseline overrides so an insufficient shared warmup cannot
    be hidden by confirm_s=0. The input dictionary is never changed.
    """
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
    if variant not in ("baseline", "improved"):
        raise ValueError("Unknown variant")
    config = dict(config)
    if variant == "baseline":
        config.update(ema_alpha=1.0, confirm_s=0.0)
    return config


def run(args):
    config = load_config(args.task, args.config, args.variant)
    metadata = make_run_metadata(student=args.student, task=args.task, config=config,
                                 video=args.video, camera=args.camera)
    metadata.update(variant=args.variant, stage="M2.3", output_profile="interactive_control",
                    control_available=True, evaluation_eligible=True, pending_components=[],
                    processing_scope="tracker_update_motion_and_control", phase="input_open")
    with ResultWriter(args.out, metadata) as result:
        report = result.report
        with ExitStack() as stack:
            source = VideoSource(video=args.video, camera=args.camera,
                                 backend=args.camera_backend or "auto", fps=args.fps)
            stack.callback(source.release)
            report.update(source_fps=source.fps, reported_fps=source.reported_fps,
                          source_frame_count=source.expected_frames, backend=source.backend)
            report["phase"] = "first_frame_read"
            item = source.read()
            frame = resize_frame(item[2], config["resize_width"])
            size = (frame.shape[1], frame.shape[0])
            report["output_size"] = list(size)
            if not args.no_display:
                stack.callback(cv2.destroyAllWindows)
            roi = args.roi
            report["phase"] = "roi_selection"
            if roi is None:
                selected = cv2.selectROI(WINDOW, frame.copy(), showCrosshair=True, fromCenter=False)
                if selected[2] == 0 or selected[3] == 0:
                    result.finish("interrupted", "roi_cancelled")
                    return report
                roi = [int(v) for v in selected]
            roi = validate_roi(roi, frame.shape)
            report["initial_roi"] = list(roi)
            report["phase"] = "tracker_init"
            tracker = initialize_tracker(args.task, frame, roi)
            judge = MotionJudge(args.task, config)
            control = widgets.initial_control(args.task)
            # dt only means something between two consecutive frames: the first
            # frame and the frame right after a reset contribute no motion.
            previous_timestamp = None
            reset_pending = True
            report["phase"] = "video_open"
            result.open_video(size, source.fps)
            end_status, reason = "failed", "exception"
            while item is not None:
                index, timestamp, _ = item
                report["phase"] = "frame_process"
                if (frame.shape[1], frame.shape[0]) != size:
                    raise VideoIOError("Input frame dimensions changed")
                if index == 0:
                    ok, box, valid = None, roi, True
                else:
                    started = perf_counter()
                    ok, box = tracker.update(frame)
                    ok, valid = bool(ok), bbox_valid(box)
                observed = box if (ok is not False and valid) else None
                motion = judge.update(observed, timestamp, size[0])
                state = motion["state"]

                if reset_pending or previous_timestamp is None:
                    dt = 0.0
                    reset_pending = False
                else:
                    dt = timestamp - previous_timestamp
                previous_timestamp = timestamp
                control = widgets.update_control(args.task, state, dt, control, config)
                processing_ms = None if index == 0 else (perf_counter() - started) * 1000
                processing_fps = 1000 / processing_ms if processing_ms and processing_ms > 0 else None

                row = dict(frame_idx=index, timestamp_s=timestamp,
                           tracker_ok=None if ok is None else int(ok), bbox_valid=int(valid),
                           x=None, y=None, w=None, h=None, feature=motion["feature"],
                           state=state, control_value=control, processing_ms=processing_ms)
                if observed is not None:
                    row.update(zip(("x", "y", "w", "h"), map(float, observed)))
                report["phase"] = "drawing"
                # draw_overlay returns a copy, so the tracker keeps reading the
                # undrawn frame on the next iteration.
                canvas = overlay.draw_overlay(frame, observed, state, {
                    "task": args.task, "fps": processing_fps,
                    "processing_ms": processing_ms, "frame_idx": index,
                    "feature": motion["feature"]})
                widgets.draw_control(canvas, args.task, control)
                report["phase"] = "frame_write"
                result.write_frame(row, canvas)
                if not args.no_display:
                    report["phase"] = "display"
                    cv2.imshow(WINDOW, canvas)
                    # Playback pacing never determines source timestamps.
                    delay = max(1, min(1000, round(1000 / source.fps))) if source.is_video else 1
                    key = cv2.waitKey(delay) & 0xFF
                    closed = cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1
                    if key in (ord("q"), ord("Q"), 27) or closed:
                        end_status = "interrupted" if source.is_video else "completed"
                        reason = "window_closed" if closed else "quit"
                        result.write_event(index, timestamp, "quit")
                        break
                    if key in (ord("r"), ord("R")) and not args.eval:
                        report["phase"] = "roi_reselection"
                        selected = cv2.selectROI(WINDOW, frame.copy(), showCrosshair=True, fromCenter=False)
                        if selected[2] == 0 or selected[3] == 0:
                            result.write_event(index, timestamp, "reset_cancelled")
                        else:
                            new_roi = validate_roi([int(v) for v in selected], frame.shape)
                            report["phase"] = "tracker_reinit"
                            tracker = initialize_tracker(args.task, frame, new_roi)
                            result.write_event(index, timestamp, "reset", new_roi)
                        # This frame has already been emitted exactly once. Seed on
                        # the next observation, so ROI pause time cannot warm up the
                        # camera history. Source indices/timestamps stay untouched.
                        judge.reset()
                        reset_pending = True
                report["phase"] = "input_read"
                item = source.read()
                if item is not None:
                    frame = resize_frame(item[2], config["resize_width"])
            else:
                end_status, reason = "completed", "eof"
        report["phase"] = "output_finalize"
        result.finish(end_status, reason)
        return report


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
