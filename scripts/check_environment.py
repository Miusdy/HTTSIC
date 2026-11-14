"""Windows environment smoke checks; synthetic frames are not experiment data."""

import argparse
from datetime import datetime, timezone, timedelta
from importlib import metadata
import json
from pathlib import Path
import platform
import site
import sys
import tempfile


def synthetic_frame():
    import numpy as np

    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    frame[140:300, 220:380] = np.random.default_rng(42).integers(
        30, 256, (160, 160, 3), dtype=np.uint8
    )
    return frame


def check_versions():
    import cv2
    import matplotlib
    import numpy as np

    providers = {}
    for name in ("opencv-python", "opencv-contrib-python", "opencv-python-headless",
                 "opencv-contrib-python-headless"):
        try:
            providers[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            continue
    if set(providers) != {"opencv-contrib-python"}:
        raise RuntimeError(f"Expected only desktop contrib OpenCV, found {providers}")
    trackers = {}
    frame = synthetic_frame()
    for name in ("KCF", "CSRT"):
        tracker = getattr(cv2, f"Tracker{name}_create")()
        init_result = tracker.init(frame, (220, 140, 160, 160))
        ok, bbox = tracker.update(frame.copy())
        if not ok or bbox[2] <= 0 or bbox[3] <= 0:
            raise RuntimeError(f"{name} synthetic update failed: {ok}, {bbox}")
        trackers[name] = {"init_return": init_result, "update_ok": bool(ok),
                          "bbox": [float(v) for v in bbox]}
    return {
        "python": sys.version, "executable": sys.executable,
        "platform": platform.platform(), "architecture": platform.architecture()[0],
        "user_site": site.getusersitepackages(), "user_site_enabled": site.ENABLE_USER_SITE,
        "packages": {**providers, "numpy": np.__version__, "matplotlib": matplotlib.__version__},
        "module_paths": {"cv2": cv2.__file__, "numpy": np.__file__, "matplotlib": matplotlib.__file__},
        "gui_build": [line.strip() for line in cv2.getBuildInformation().splitlines()
                      if "GUI:" in line],
        "synthetic_trackers": trackers,
    }


def check_codecs():
    import cv2

    results = {}
    with tempfile.TemporaryDirectory(prefix="httsic codec ") as directory:
        for codec, extension in (("mp4v", ".mp4"), ("MJPG", ".avi")):
            path = Path(directory) / ("synthetic video" + extension)
            writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*codec), 15, (640, 480))
            try:
                if not writer.isOpened():
                    raise RuntimeError(f"Cannot open writer: {codec}")
                for _ in range(12):
                    writer.write(synthetic_frame())
            finally:
                writer.release()
            capture = cv2.VideoCapture(str(path))
            try:
                if not capture.isOpened():
                    raise RuntimeError(f"Cannot reopen {codec} output")
                fps = capture.get(cv2.CAP_PROP_FPS)
                count = 0
                while True:
                    ok, frame = capture.read()
                    if not ok:
                        break
                    if frame.shape != (480, 640, 3):
                        raise RuntimeError(f"Unexpected decoded frame shape: {frame.shape}")
                    count += 1
                if count != 12 or abs(fps - 15) > 0.01:
                    raise RuntimeError(f"Roundtrip mismatch: {codec}, frames={count}, fps={fps}")
                results[codec] = {"written_frames": 12, "decoded_frames": count, "fps": fps}
            finally:
                capture.release()
    return results


def check_plot():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import cv2

    with tempfile.TemporaryDirectory(prefix="httsic plot ") as directory:
        path = Path(directory) / "synthetic.png"
        fig, ax = plt.subplots()
        try:
            ax.plot([0, 1, 2], [0, 1, 0])
            ax.set_title("Synthetic environment check")
            fig.savefig(path)
        finally:
            plt.close(fig)
        image = cv2.imread(str(path))
        if image is None:
            raise RuntimeError("Cannot decode matplotlib PNG")
        return {"png_shape": list(image.shape)}


def check_camera(index, backend):
    import cv2

    api = {"auto": cv2.CAP_ANY, "dshow": cv2.CAP_DSHOW, "msmf": cv2.CAP_MSMF}[backend]
    capture = cv2.VideoCapture(index, api)
    try:
        if not capture.isOpened():
            raise RuntimeError(f"Cannot open camera {index}, backend={backend}")
        capture.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        count = 0
        for _ in range(5):
            ok, frame = capture.read()
            if not ok:
                raise RuntimeError(f"Camera read failed after {count} frames")
            count += 1
        return {"index": index, "backend": capture.getBackendName(),
                "frames_read": count, "shape": list(frame.shape),
                "reported_fps": capture.get(cv2.CAP_PROP_FPS), "images_saved": False}
    finally:
        capture.release()


def check_gui(with_roi):
    import cv2

    frame = synthetic_frame()
    name = "HTTSIC environment - synthetic"
    result = {}
    try:
        cv2.putText(frame, "Synthetic check: close window or press Q", (12, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 1)
        cv2.imshow(name, frame)
        while True:
            key = cv2.waitKey(50) & 0xFF
            if key in (ord("q"), 27):
                result["window_exit"] = "key"
                break
            if cv2.getWindowProperty(name, cv2.WND_PROP_VISIBLE) < 1:
                result["window_exit"] = "close_button"
                break
        cv2.destroyAllWindows()
        if with_roi:
            roi = cv2.selectROI("HTTSIC ROI - select then Enter", frame, False, False)
            if roi[2] <= 0 or roi[3] <= 0:
                raise RuntimeError("ROI confirmation check requires a nonempty selection")
            result["confirmed_roi"] = list(roi)
            cv2.destroyAllWindows()
            cancelled = cv2.selectROI("HTTSIC ROI - press C to cancel", frame, False, False)
            if cancelled[2] != 0 or cancelled[3] != 0:
                raise RuntimeError("ROI cancellation check expected an empty selection")
            result["cancelled_roi"] = list(cancelled)
    finally:
        cv2.destroyAllWindows()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codecs", action="store_true", help="Write/read temporary MP4 and AVI")
    parser.add_argument("--plot", action="store_true", help="Render/decode a temporary PNG")
    parser.add_argument("--gui", action="store_true", help="Show a native window; close it or press Q")
    parser.add_argument("--roi", action="store_true", help="With --gui, select an ROI then test cancellation")
    parser.add_argument("--camera", type=int, help="Read five frames without saving or displaying them")
    parser.add_argument("--camera-backend", choices=("auto", "dshow", "msmf"), default="auto")
    parser.add_argument("--report", type=Path, help="Write JSON evidence to a new file")
    args = parser.parse_args()
    if args.roi and not args.gui:
        parser.error("--roi requires --gui")
    if args.camera is not None and args.camera < 0:
        parser.error("--camera must be nonnegative")
    if args.report and args.report.exists():
        parser.error("--report already exists; use a new filename")
    report = {"checked_at": datetime.now(timezone(timedelta(hours=8))).isoformat(),
              "versions_and_api": check_versions()}
    if args.codecs:
        report["synthetic_codecs"] = check_codecs()
    if args.plot:
        report["synthetic_plot"] = check_plot()
    if args.camera is not None:
        report["camera"] = check_camera(args.camera, args.camera_backend)
    if args.gui:
        report["gui"] = check_gui(args.roi)
    output = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    print(output)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x", encoding="utf-8") as handle:
            handle.write(output + "\n")


if __name__ == "__main__":
    main()
