"""Standalone raw camera recorder (roadmap M4.1).

Records untouched frames to ``data/<student>/raw/<raw_id>.avi`` and appends one
row to ``data/<student>/manifest.csv``. The tracking loop is never started, so
the recording keeps the original footage; the preview window gets a separate
drawn copy that is never written to disk.

Manifest fields and the ID rules are imported from ``prepare_data`` so the
recorder and the cleaning tool cannot drift apart.
"""

from __future__ import annotations

import argparse
import csv
import math
from datetime import datetime, timezone
from pathlib import Path

import cv2

import video_io
from prepare_data import MANIFEST_FIELDS, identifier

ROOT = Path(__file__).resolve().parent

WIDTH, HEIGHT = 640, 480
REQUESTED_FPS = 30.0
CODEC = "MJPG"
EXTENSION = ".avi"
WINDOW = "HTTSIC recorder"
QUIT_KEYS = (ord("q"), ord("Q"), 27)

CONDITIONS = ("simple", "clutter", "challenge")
SPLITS = ("tune", "test")
BACKENDS = ("auto", "dshow", "msmf")

#: A recording whose measured rate drifts more than this fraction from the
#: requested rate gets flagged: its media seconds are not physical time.
FPS_TOLERANCE = 0.15
#: Below this elapsed time the measured rate is too noisy to judge.
MIN_ELAPSED_FOR_RATE_CHECK = 1.0


class CaptureError(video_io.VideoIOError):
    """A failed capture, with the number of frames already handed to the writer."""

    def __init__(self, message, frames):
        super().__init__(message)
        self.frames = frames


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Record original camera footage and append it to the manifest.")
    parser.add_argument("--student", required=True, help="owner id, e.g. lilei")
    parser.add_argument("--camera", type=int, required=True, help="OpenCV camera index")
    parser.add_argument("--raw-id", required=True, help="unique id, e.g. LL_simple_01")
    parser.add_argument("--condition", required=True, choices=CONDITIONS)
    parser.add_argument("--split", required=True, choices=SPLITS)
    parser.add_argument("--seconds", type=float, required=True, help="target duration")
    parser.add_argument("--backend", default="auto", choices=BACKENDS)
    parser.add_argument("--notes", default="", help="free text stored in the manifest")
    parser.add_argument("--no-preview", action="store_true", help="record without a window")
    parser.add_argument("--root", type=Path, default=ROOT,
                        help="repository root (defaults to this file's directory)")
    return parser.parse_args(argv)


def target_path(root, student: str, raw_id: str) -> Path:
    """Return ``data/<student>/raw/<raw_id>.avi`` under ``root``."""
    return Path(root) / "data" / student / "raw" / f"{raw_id}{EXTENSION}"


def capture_loop(capture, writer, seconds: float, *, preview: bool = True,
                 clock=None) -> tuple[int, float]:
    """Copy frames from ``capture`` to ``writer`` until the time budget is spent.

    Returns ``(frame_count, elapsed_seconds)``. The frame written to disk is the
    one read from the camera; any overlay lives on a separate copy.
    """
    if clock is None:
        from time import monotonic as clock

    frames = 0
    started = clock()
    while True:
        ok, frame = capture.read()
        if not ok or frame is None:
            raise CaptureError(f"Camera read failed at frame {frames}", frames)
        if frame.shape != (HEIGHT, WIDTH, 3):
            raise CaptureError(f"Camera frame shape {frame.shape}; expected {(HEIGHT, WIDTH, 3)}", frames)
        writer.write(frame)
        frames += 1

        elapsed = clock() - started
        if preview:
            shown = frame.copy()
            cv2.putText(shown, f"REC {elapsed:5.1f}s  Q: stop",
                        (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2,
                        cv2.LINE_AA)
            cv2.imshow(WINDOW, shown)
            key = cv2.waitKey(1) & 0xFF
            closed = cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1
            if key in QUIT_KEYS or closed:
                break

        if elapsed >= seconds:
            break

    return frames, clock() - started


def append_manifest(path, row: dict) -> None:
    """Append one row, writing the header only when the file is new.

    ``utf-8-sig`` is safe in append mode: Python emits the BOM only at the start
    of the file, so repeated appends do not scatter BOMs mid-file (verified).
    """
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fresh = not target.exists() or target.stat().st_size == 0
    with target.open("a", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=MANIFEST_FIELDS)
        if fresh:
            writer.writeheader()
        writer.writerow({field: row.get(field, "") for field in MANIFEST_FIELDS})


def _rate_note(measured: float, elapsed: float, notes: str) -> str:
    """Flag recordings whose measured rate cannot stand in for physical time."""
    if elapsed < MIN_ELAPSED_FOR_RATE_CHECK or measured <= 0:
        return notes
    drift = abs(measured - REQUESTED_FPS) / REQUESTED_FPS
    if drift <= FPS_TOLERANCE:
        return notes
    flag = f"time distortion ({drift:.0%} off requested fps); re-record"
    return f"{notes}; {flag}" if notes else flag


def record(args) -> dict:
    """Run one recording session and return the manifest row that was appended."""
    root = Path(args.root)
    if not math.isfinite(args.seconds) or args.seconds <= 0:
        raise SystemExit("--seconds must be finite and positive")
    identifier(args.student)
    identifier(args.raw_id)

    target = target_path(root, args.student, args.raw_id)
    if target.exists():
        raise SystemExit(f"Refusing to overwrite existing recording: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)

    capture = video_io.open_camera(args.camera, args.backend)
    try:
        capture.set(cv2.CAP_PROP_FPS, REQUESTED_FPS)
        writer = video_io.open_writer(target, CODEC, REQUESTED_FPS, (WIDTH, HEIGHT))
        try:
            try:
                frames, elapsed = capture_loop(capture, writer, args.seconds,
                                               preview=not args.no_preview)
            finally:
                writer.release()
        except CaptureError as error:
            if error.frames == 0:
                target.unlink(missing_ok=True)
            else:
                error.add_note(f"Partial recording retained at {target}; not added to manifest")
            raise
    finally:
        capture.release()
        if not args.no_preview:
            cv2.destroyAllWindows()

    if frames == 0:
        target.unlink(missing_ok=True)
        raise SystemExit("No frames were captured; nothing was written")

    # Decode the closed file so a truncated or mis-encoded recording is caught
    # before it enters the manifest.
    video_io.verify_video(target, frames, (WIDTH, HEIGHT), REQUESTED_FPS)

    duration_s = frames / REQUESTED_FPS
    measured = frames / elapsed if elapsed > 0 else 0.0
    relative = target.resolve().relative_to(root.resolve()).as_posix()
    row = dict(
        raw_id=args.raw_id,
        owner=args.student,
        path=relative,
        captured_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        device=f"opencv-index:{args.camera}",
        width=WIDTH,
        height=HEIGHT,
        fps=f"{REQUESTED_FPS:.3f}",
        frame_count=frames,
        duration_s=f"{duration_s:.3f}",
        capture_elapsed_s=f"{elapsed:.3f}",
        measured_capture_fps=f"{measured:.3f}",
        condition=args.condition,
        split=args.split,
        notes=_rate_note(measured, elapsed, args.notes),
    )
    append_manifest(Path(root) / "data" / args.student / "manifest.csv", row)
    return row


def main(argv=None):
    args = parse_args(argv)
    try:
        row = record(args)
    except video_io.VideoIOError as error:
        raise SystemExit(f"Recording failed: {error}") from error

    print(f"recorded {row['frame_count']} frames in {row['capture_elapsed_s']} s")
    print(f"media duration {row['duration_s']} s at {row['fps']} fps "
          f"(measured {row['measured_capture_fps']} fps)")
    print(f"path {row['path']}")
    if row["notes"]:
        print(f"notes: {row['notes']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
