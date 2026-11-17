"""Apply a human cleaning plan without changing raw footage or inventing labels."""

import argparse
import csv
import math
from pathlib import Path
import re
import shutil
import sys

from video_io import VideoIOError, VideoSource, open_writer, resize_frame, verify_video


ROOT = Path(__file__).resolve().parent
PLAN_FIELDS = "raw_id,clean_id,start_s,end_s,operation,reason".split(",")
LOG_FIELDS = ("raw_id,clean_id,operator,start_s,end_s,operation,reason,input_fps,"
              "output_fps,output_width,output_height,output_frames,output_path,status").split(",")
MANIFEST_FIELDS = ("raw_id,owner,path,captured_at,device,width,height,fps,frame_count,"
                   "duration_s,capture_elapsed_s,measured_capture_fps,condition,split,notes").split(",")


def read_csv(path, fields):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != fields:
            raise ValueError(f"Unexpected CSV header: {path}; expected {','.join(fields)}")
        rows = list(reader)
    if any(None in row or any(value is None for value in row.values()) for row in rows):
        raise ValueError(f"Malformed CSV row: {path}")
    return rows


def contained(path, parent):
    path = path.resolve()
    if not path.is_relative_to(parent.resolve()):
        raise ValueError(f"Path must stay inside {parent}: {path}")
    return path


def identifier(value):
    # Portable Windows filenames; no path traversal, ADS, trailing dots or devices.
    if (not re.fullmatch(r"[A-Za-z0-9_-]+", value)
            or value.upper() in {"CON", "PRN", "AUX", "NUL", *[f"{p}{i}" for p in ("COM", "LPT") for i in range(1, 10)]}):
        raise ValueError(f"Invalid ID: {value!r}")


def prepare(student, plan, *, root=ROOT):
    """Validate the entire batch first; append one actual log per attempted item.

    Completed items survive later failures. Failed IDs remain reserved in the log;
    partial outputs are retained for inspection and never silently reused.
    """
    if student not in ("lilei", "xuwenjie"):
        raise ValueError("Unknown student")
    root = Path(root).resolve()
    personal = contained(root / "data" / student, root / "data")
    raw_dir = contained(personal / "raw", personal)
    clean_dir = contained(personal / "clean", personal)
    log_path = contained(personal / "cleaning_log.csv", personal)
    plan = Path(plan).resolve()
    manifest_path = personal / "manifest.csv"
    if plan in (log_path, manifest_path.resolve()):
        raise ValueError("Plan must be separate from manifest and actual log")
    manifest = read_csv(manifest_path, MANIFEST_FIELDS)
    sources = {}
    paths = set()
    for row in manifest:
        identifier(row["raw_id"])
        if row["raw_id"] in sources or row["owner"] != student:
            raise ValueError("Duplicate raw_id or mismatched manifest owner")
        if row["condition"] not in ("simple", "clutter", "challenge") or row["split"] not in ("tune", "test"):
            raise ValueError("Invalid manifest condition/split")
        relative = Path(row["path"])
        if relative.is_absolute() or relative.drive or not row["path"]:
            raise ValueError("Manifest paths must be repository-relative")
        source = contained(root / relative, raw_dir)
        if source in paths:
            raise ValueError("Same raw path has multiple IDs (possible split leakage)")
        paths.add(source)
        sources[row["raw_id"]] = source
    used = {row["clean_id"].casefold() for row in read_csv(log_path, LOG_FIELDS)} if log_path.exists() else set()
    jobs = []
    for row in read_csv(plan, PLAN_FIELDS):
        identifier(row["clean_id"])
        if row["clean_id"].casefold() in used:
            raise ValueError(f"Duplicate or previously logged clean_id: {row['clean_id']}")
        used.add(row["clean_id"].casefold())
        if row["raw_id"] not in sources:
            raise ValueError(f"Unknown raw_id: {row['raw_id']}")
        source = sources[row["raw_id"]]
        if not source.is_file():
            raise ValueError(f"Missing raw video: {source}")
        operation = row["operation"]
        if operation not in ("trim_resize", "copy", "exclude") or not row["reason"].strip():
            raise ValueError("Valid operation and a human quality/preparation/end-stage reason required")
        start = end = None
        if row["start_s"] or row["end_s"]:
            start, end = float(row["start_s"]), float(row["end_s"])
            if not (math.isfinite(start) and math.isfinite(end) and 0 <= start < end):
                raise ValueError("Require finite 0 <= start_s < end_s")
        if operation == "trim_resize" and start is None:
            raise ValueError("trim_resize requires start_s and end_s")
        if operation == "copy" and start is not None:
            raise ValueError("copy is whole-file only; leave times empty")
        suffix = source.suffix if operation == "copy" else ".mp4"
        output = contained(clean_dir / (row["clean_id"] + suffix), clean_dir)
        if output.exists() or (clean_dir.exists() and any(p.stem.casefold() == row["clean_id"].casefold() for p in clean_dir.iterdir())):
            raise ValueError(f"Output clean_id already exists: {row['clean_id']}")
        jobs.append((row, source, output, start, end))
    if not jobs:
        raise ValueError("Cleaning plan is empty")
    clean_dir.mkdir(parents=True, exist_ok=True)
    new_log = not log_path.exists()
    with log_path.open("a", encoding="utf-8-sig", newline="") as stream:
        logger = csv.DictWriter(stream, fieldnames=LOG_FIELDS)
        if new_log:
            logger.writeheader()
            stream.flush()
        for row, source, output, start, end in jobs:
            result = dict.fromkeys(LOG_FIELDS, "")
            result.update(row, operator=student, output_frames=0, status="failed")
            try:
                if row["operation"] == "exclude":
                    result["status"] = "excluded"
                else:
                    process_video(source, output, start, end, row["operation"], result, root)
                    result["status"] = "completed"
            finally:
                logger.writerow(result)
                stream.flush()
    return len(jobs)


def process_video(source, output, start, end, operation, result, root):
    reader = VideoSource(video=source)
    writer = None
    size = None
    count = 0
    try:
        result["input_fps"] = reader.fps
        while (item := reader.read()) is not None:
            _, timestamp, frame = item
            if operation == "trim_resize" and not start <= timestamp < end:
                continue
            if operation == "trim_resize":
                frame = resize_frame(frame, 640)
            current_size = (frame.shape[1], frame.shape[0])
            if size is not None and current_size != size:
                raise VideoIOError("Raw video dimensions changed")
            size = current_size
            if operation == "trim_resize":
                if writer is None:
                    # Reserve the exact path exclusively before OpenCV opens it.
                    with output.open("xb"):
                        pass
                    result["output_path"] = output.relative_to(root).as_posix()
                    writer = open_writer(output, "mp4v", reader.fps, size)
                writer.write(frame)
            count += 1
            if operation == "trim_resize":
                result.update(output_frames=count, output_fps=reader.fps,
                              output_width=size[0], output_height=size[1])
        if not count:
            raise VideoIOError("Selected interval contains no decodable frames")
        if operation == "trim_resize" and end > reader.frame_idx / reader.fps + 1e-9:
            raise VideoIOError("Trim end exceeds actual source duration")
        if writer is not None:
            writer.release()
            writer = None
        if operation == "copy":
            with output.open("xb") as destination:
                result["output_path"] = output.relative_to(root).as_posix()
                with source.open("rb") as original:
                    shutil.copyfileobj(original, destination)
        verify_video(output, count, size, reader.fps)
        result.update(output_frames=count, output_fps=reader.fps,
                      output_width=size[0], output_height=size[1])
    finally:
        if writer is not None:
            writer.release()
        reader.release()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, epilog=(
        "Reasons must describe footage quality or preparation/end stages, never algorithm performance. "
        "trim_resize writes MP4; copy preserves bytes and source extension. Failed outputs/logs are retained."))
    parser.add_argument("--student", required=True, choices=("lilei", "xuwenjie"))
    parser.add_argument("--plan", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        count = prepare(args.student, args.plan)
    except (ValueError, OSError, VideoIOError) as error:
        print(f"Cleaning failed: {error}", file=sys.stderr)
        return 1
    print(f"Processed {count} plan items; see data/{args.student}/cleaning_log.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
