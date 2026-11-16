"""M1 software checks only: synthetic footage is not personal experiment data."""

from contextlib import redirect_stderr
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import cv2
import numpy as np

import main
from tracking import initialize_tracker, validate_roi
from video_io import VideoIOError, VideoSource, resize_frame


ROOT = Path(__file__).resolve().parents[1]
ROI = (180, 140, 120, 120)


def write_synthetic(path, count=12, fps=15):
    """A textured square translates slowly; no human or ground-truth hand labels."""
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), fps, (640, 480))
    try:
        if not writer.isOpened():
            raise RuntimeError("Synthetic fixture writer unavailable")
        texture = np.random.default_rng(42).integers(30, 256, (120, 120, 3), dtype=np.uint8)
        for index in range(count):
            frame = np.zeros((480, 640, 3), dtype=np.uint8)
            x = ROI[0] + index % 60
            frame[140:260, x:x + 120] = texture
            writer.write(frame)
    finally:
        writer.release()


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="httsic synthetic test ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.video = self.root / "synthetic input.avi"
        write_synthetic(self.video)

    def args(self, task="kcf", output="output", extra=()):
        return main.parse_args([
            "--task", task, "--student", "lilei", "--video", str(self.video),
            "--roi", *map(str, ROI), "--no-display", "--out", str(self.root / output), *extra])

    def rows(self, output="output"):
        with (self.root / output / "raw_boxes.csv").open(encoding="utf-8-sig", newline="") as stream:
            return list(csv.DictReader(stream))

    def test_two_real_trackers_csv_video_and_timestamps(self):
        for task in ("kcf", "csrt"):
            with self.subTest(task=task):
                # A valid source FPS must win over --fps.
                args = self.args(task, task, ("--fps", "99"))
                with patch("main.cv2.imshow", side_effect=AssertionError("headless created window")), \
                        patch("main.cv2.selectROI", side_effect=AssertionError("headless selected ROI")):
                    report = main.run(args)
                self.assertEqual((report["status"], report["stop_reason"]), ("completed", "eof"))
                self.assertEqual(report["processed_frames"], 12)
                self.assertEqual(report["decoded_output_frames"], 12)
                self.assertEqual(report["source_fps"], 15)
                rows = self.rows(task)
                self.assertEqual([int(row["frame_idx"]) for row in rows], list(range(12)))
                self.assertEqual(rows[0]["tracker_ok"], "")
                self.assertEqual(rows[0]["bbox_valid"], "1")
                self.assertEqual(float(rows[0]["area"]), 14400)
                for index, row in enumerate(rows):
                    self.assertAlmostEqual(float(row["timestamp_s"]), index / 15)
                self.assertTrue(all(row["tracker_ok"] == "1" for row in rows[1:]))
                with (args.out / "m1_run.json").open(encoding="utf-8") as stream:
                    self.assertEqual(json.load(stream), json.loads(json.dumps(report)))

    def test_cli_subprocess_and_mjpg_output(self):
        config = main.load_config("kcf")
        config.update(video_codec="MJPG", video_extension=".avi")
        config_path = self.root / "IO config.json"
        config_path.write_text(json.dumps(config), encoding="utf-8")
        result = subprocess.run([
            sys.executable, str(ROOT / "main.py"), "--task", "kcf", "--student", "lilei",
            "--video", str(self.video), "--out", str(self.root / "cli output"),
            "--roi", *map(str, ROI), "--no-display", "--config", str(config_path)],
            capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["decoded_output_frames"], 12)
        self.assertTrue((self.root / "cli output" / "annotated.avi").exists())

    def test_lost_invalid_boxes_and_recovery_keep_all_frames(self):
        tracker = Mock()
        tracker.update.side_effect = [
            (False, ROI), (True, (0, 0, 0, 12)), (True, (0, 0, float("nan"), 12)),
            *[(True, ROI)] * 8]
        with patch("main.initialize_tracker", return_value=tracker):
            main.run(self.args())
        rows = self.rows()
        self.assertEqual(len(rows), 12)
        self.assertEqual(rows[1]["tracker_ok"], "0")
        self.assertEqual(rows[1]["bbox_valid"], "1")
        self.assertEqual(rows[2]["tracker_ok"], "1")
        self.assertEqual(rows[2]["bbox_valid"], "0")
        for row in rows[1:4]:
            self.assertTrue(all(row[key] == "" for key in ("x", "y", "w", "h", "area")))
        self.assertEqual(rows[4]["x"], "180.0")

    def test_output_conflict_preserves_existing_file(self):
        output = self.root / "output"
        output.mkdir()
        marker = output / "keep.txt"
        marker.write_text("existing user data", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "empty directory"):
            main.run(self.args())
        self.assertEqual(marker.read_text(encoding="utf-8"), "existing user data")
        self.assertEqual(list(output.iterdir()), [marker])

    def test_quit_cancel_and_unexpected_error_release_source(self):
        for action in ("quit", "cancel", "bug"):
            with self.subTest(action=action):
                args = self.args(output=action)
                args.no_display = False
                source = VideoSource(video=self.video)
                if action == "cancel":
                    args.roi = None
                with patch("main.VideoSource", return_value=source), \
                        patch("main.cv2.imshow"), patch("main.cv2.destroyAllWindows"), \
                        patch("main.cv2.getWindowProperty", return_value=1), \
                        patch("main.cv2.waitKey", return_value=ord("q")), \
                        patch("main.cv2.selectROI", return_value=(0, 0, 0, 0)):
                    if action == "bug":
                        with patch("main.initialize_tracker", side_effect=TypeError("programming error")):
                            with self.assertRaisesRegex(TypeError, "programming error"):
                                main.run(args)
                    else:
                        result = main.run(args)
                        self.assertEqual(result["status"], "interrupted")
                        self.assertEqual(result["processed_frames"], 1 if action == "quit" else 0)
                        self.assertEqual(result["stop_reason"], "quit" if action == "quit" else "roi_cancelled")
                self.assertFalse(source.capture.isOpened())
                if action == "bug":
                    report = json.loads((args.out / "m1_run.json").read_text(encoding="utf-8"))
                    self.assertEqual(report["status"], "failed")

    def test_tracker_input_not_drawn_on(self):
        tracker = Mock()
        def update(frame):
            self.assertLess(int(frame[:50].max()), 10)
            return True, ROI
        tracker.update.side_effect = update
        with patch("main.initialize_tracker", return_value=tracker):
            main.run(self.args())
        self.assertEqual(tracker.update.call_count, 11)

    def test_invalid_cli_combinations(self):
        base = ["--task", "kcf", "--student", "lilei", "--out", "unused"]
        cases = [[], ["--video", "a", "--camera", "0"], ["--camera", "0", "--no-display"],
                 ["--video", "a", "--no-display"], ["--camera", "-1"],
                 ["--video", "a", "--fps", "nan"], ["--camera", "0", "--fps", "15"],
                 ["--video", "a", "--camera-backend", "auto"],
                 # --eval 是合法参数，但只对 video 生效，且必须匹配 student -> task。
                 ["--camera", "0", "--eval"], ["--video", "a", "--student", "xuwenjie", "--eval"]]
        for extra in cases:
            with self.subTest(extra=extra), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as raised:
                    main.parse_args(base + extra)
                self.assertEqual(raised.exception.code, 2)

    def test_bad_roi_and_mirror_fail_explicitly(self):
        for roi in ((-1, 0, 20, 20), (0, 0, 0, 20), (620, 0, 30, 30)):
            with self.assertRaises(ValueError):
                validate_roi(roi, (480, 640, 3))
        config = main.load_config("kcf")
        config["mirror"] = True
        path = self.root / "mirrored.json"
        path.write_text(json.dumps(config), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "mirror=false"):
            main.load_config("kcf", path)

    def test_resize_proportional_height_with_even_padding(self):
        frame = np.zeros((301, 640, 3), dtype=np.uint8)
        frame[-1] = 100
        resized = resize_frame(frame, 640)
        self.assertEqual(resized.shape, (302, 640, 3))
        np.testing.assert_array_equal(resized[:301], frame)
        np.testing.assert_array_equal(resized[301], frame[300])

    def test_none_init_is_success_false_is_failure(self):
        tracker = Mock()
        tracker.init.return_value = None
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        with patch("tracking.create_tracker", return_value=tracker):
            self.assertIs(initialize_tracker("kcf", frame, ROI), tracker)
            tracker.init.return_value = False
            with self.assertRaisesRegex(RuntimeError, "initialization returned failure"):
                initialize_tracker("kcf", frame, ROI)

    def test_missing_input_records_failure(self):
        args = self.args()
        args.video = self.root / "missing.avi"
        with self.assertRaises(VideoIOError):
            main.run(args)
        report = json.loads((args.out / "m1_run.json").read_text(encoding="utf-8"))
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["processed_frames"], 0)

    def test_writer_failure_releases_input_and_records_failure(self):
        source = VideoSource(video=self.video)
        with patch("main.VideoSource", return_value=source), \
                patch("main.open_writer", side_effect=VideoIOError("writer unavailable")):
            with self.assertRaisesRegex(VideoIOError, "writer unavailable"):
                main.run(self.args())
        self.assertFalse(source.capture.isOpened())
        report = json.loads((self.root / "output/m1_run.json").read_text(encoding="utf-8"))
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["processed_frames"], 0)

    def test_keyboard_interrupt_releases_and_marks_partial_run(self):
        tracker = Mock()
        tracker.update.side_effect = KeyboardInterrupt
        source = VideoSource(video=self.video)
        with patch("main.VideoSource", return_value=source), \
                patch("main.initialize_tracker", return_value=tracker):
            with self.assertRaises(KeyboardInterrupt):
                main.run(self.args())
        self.assertFalse(source.capture.isOpened())
        report = json.loads((self.root / "output/m1_run.json").read_text(encoding="utf-8"))
        self.assertEqual(report["status"], "interrupted")
        self.assertEqual(report["stop_reason"], "keyboard_interrupt")
        self.assertEqual(report["processed_frames"], 1)
        capture = cv2.VideoCapture(str(self.root / "output/annotated.mp4"))
        try:
            self.assertTrue(capture.read()[0])
            self.assertFalse(capture.read()[0])
        finally:
            capture.release()

    def test_camera_monotonic_timestamps_and_read_failure(self):
        capture = Mock()
        capture.get.return_value = 30
        frame = np.zeros((10, 10, 3), dtype=np.uint8)
        capture.read.side_effect = [(True, frame), (True, frame), (False, None)]
        with patch("video_io.open_camera", return_value=capture), \
                patch("video_io.time.monotonic", side_effect=[50.0, 50.125, 50.2]):
            source = VideoSource(camera=0)
            try:
                self.assertEqual(source.read()[:2], (0, 0))
                self.assertEqual(source.read()[:2], (1, 0.125))
                with self.assertRaisesRegex(VideoIOError, "Camera read failed"):
                    source.read()
            finally:
                source.release()
        capture.release.assert_called_once()

    def test_missing_fps_fallback_and_truncated_input(self):
        capture = Mock()
        capture.get.side_effect = lambda prop: 0 if prop == cv2.CAP_PROP_FPS else 3
        frame = np.zeros((10, 10, 3), dtype=np.uint8)
        capture.read.side_effect = [(True, frame), (False, None)]
        with patch("video_io.cv2.VideoCapture", return_value=capture):
            with self.assertRaisesRegex(VideoIOError, "FPS unavailable"):
                VideoSource(video="synthetic")
            source = VideoSource(video="synthetic", fps=20)
            try:
                self.assertEqual(source.fps, 20)
                self.assertEqual(source.read()[:2], (0, 0))
                with self.assertRaisesRegex(VideoIOError, "ended early"):
                    source.read()
            finally:
                source.release()


if __name__ == "__main__":
    unittest.main()
