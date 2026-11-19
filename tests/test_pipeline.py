"""Pipeline software checks only: synthetic footage is not personal experiment data."""

from contextlib import redirect_stderr
import csv
import hashlib
import io
import json
import math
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
        with (self.root / output / "predictions.csv").open(encoding="utf-8-sig", newline="") as stream:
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
                self.assertEqual(rows[0]["state"], "UNKNOWN")
                self.assertEqual(rows[0]["processing_ms"], "")
                # Controls are integrated: every frame carries a finite value
                # inside the task's range instead of an empty column.
                values = [float(row["control_value"]) for row in rows]
                self.assertTrue(all(math.isfinite(value) for value in values))
                low, high = ((0.0, 1.0) if task == "kcf" else (20.0, 90.0))
                self.assertTrue(all(low <= value <= high for value in values))
                self.assertEqual(values[0], 0.5 if task == "kcf" else 45.0)
                self.assertEqual(report["output_profile"], "interactive_control")
                self.assertTrue(report["evaluation_eligible"])
                self.assertTrue(report["control_available"])
                self.assertEqual(report["processing_scope"], "tracker_update_motion_and_control")
                self.assertEqual(report["initial_roi"], list(ROI))
                self.assertEqual(report["config"], main.load_config(task))
                self.assertEqual(report["clean_id"], self.video.stem)
                self.assertTrue(report["finished_at"])
                self.assertIsNone(report["error_type"])
                for name in ("python_version", "opencv_version", "numpy_version", "windows_version"):
                    self.assertTrue(report[name])
                self.assertEqual(float(rows[0]["w"]) * float(rows[0]["h"]), 14400)
                for index, row in enumerate(rows):
                    self.assertAlmostEqual(float(row["timestamp_s"]), index / 15)
                self.assertTrue(all(row["tracker_ok"] == "1" for row in rows[1:]))
                with (args.out / "run.json").open(encoding="utf-8") as stream:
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

    def test_same_video_saved_roi_and_config_replay_in_fresh_processes(self):
        # Non-integer FPS and a non-default resize expose source-time/coordinate errors.
        # These are synthetic diagnostics, never formal student experiments.
        write_synthetic(self.video, count=18, fps=29.97)
        source_digest = hashlib.sha256(self.video.read_bytes()).hexdigest()
        capture = cv2.VideoCapture(str(self.video))
        try:
            fps = capture.get(cv2.CAP_PROP_FPS)
            source_count = 0
            while True:
                ok, frame = capture.read()
                if not ok:
                    break
                self.assertEqual(frame.shape, (480, 640, 3))
                source_count += 1
        finally:
            capture.release()
        self.assertEqual(source_count, 18)
        scaled_roi = [90, 70, 60, 60]
        for task, codec, extension in (("kcf", "mp4v", ".mp4"), ("csrt", "MJPG", ".avi")):
            with self.subTest(task=task):
                config = main.load_config(task)
                config.update(resize_width=320, video_codec=codec, video_extension=extension)
                config_path = self.root / f"{task} replay config.json"
                config_path.write_text(json.dumps(config), encoding="utf-8")
                runs = []
                for attempt in range(2):
                    output = self.root / f"{task} replay {attempt}"
                    # Replay the actual persisted ROI and effective config, not a second guess.
                    roi = scaled_roi if not runs else runs[0][0]["initial_roi"]
                    if runs:
                        config_path.write_text(json.dumps(runs[0][0]["config"]), encoding="utf-8")
                    completed = subprocess.run([
                        sys.executable, str(ROOT / "main.py"), "--task", task, "--student", "lilei",
                        "--video", str(self.video), "--roi", *map(str, roi), "--no-display",
                        "--config", str(config_path), "--out", str(output)],
                        capture_output=True, text=True, encoding="utf-8", timeout=30)
                    self.assertEqual(completed.returncode, 0, completed.stderr)
                    report = json.loads((output / "run.json").read_text(encoding="utf-8"))
                    rows = self.rows(output.name)
                    self.assertEqual((report["status"], report["stop_reason"]), ("completed", "eof"))
                    self.assertEqual(report["processed_frames"], source_count)
                    self.assertEqual(report["decoded_output_frames"], source_count)
                    self.assertEqual(report["initial_roi"], scaled_roi)
                    self.assertEqual(report["output_size"], [320, 240])
                    self.assertEqual(report["config"], config)
                    self.assertEqual(report["source_fps"], fps)
                    self.assertEqual(report["write_fps"], fps)
                    self.assertTrue(report["evaluation_eligible"])
                    self.assertEqual([int(row["frame_idx"]) for row in rows], list(range(source_count)))
                    self.assertEqual([float(rows[0][key]) for key in ("x", "y", "w", "h")], scaled_roi)
                    for index, row in enumerate(rows):
                        self.assertAlmostEqual(float(row["timestamp_s"]), index / fps, places=12)
                        self.assertEqual(row["bbox_valid"], "1")
                        self.assertTrue(math.isfinite(float(row["control_value"])))
                        if index:
                            self.assertEqual(row["tracker_ok"], "1")
                    with (output / "events.csv").open(encoding="utf-8-sig", newline="") as stream:
                        reader = csv.DictReader(stream)
                        self.assertIn("event", reader.fieldnames)
                        self.assertEqual(list(reader), [])
                    # Independently decode every output frame, rather than trusting run.json.
                    capture = cv2.VideoCapture(str(output / ("annotated" + extension)))
                    try:
                        self.assertTrue(capture.isOpened())
                        decoded = 0
                        while True:
                            ok, frame = capture.read()
                            if not ok:
                                break
                            self.assertEqual(frame.shape, (240, 320, 3))
                            decoded += 1
                        self.assertEqual(decoded, source_count)
                    finally:
                        capture.release()
                    runs.append((report, rows))
                for first, second in zip(runs[0][1], runs[1][1]):
                    for key in first:
                        if key == "processing_ms":
                            continue  # Wall-clock performance is not a reproducibility invariant.
                        if key in ("x", "y", "w", "h", "feature", "timestamp_s") and first[key]:
                            self.assertAlmostEqual(float(first[key]), float(second[key]), delta=1e-9)
                        else:
                            self.assertEqual(first[key], second[key])
        self.assertEqual(hashlib.sha256(self.video.read_bytes()).hexdigest(), source_digest)

    def test_replay_refuses_completed_output_without_changing_any_artifact(self):
        args = self.args()
        main.run(args)
        before = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                  for path in args.out.iterdir()}
        self.assertEqual(set(before), {"run.json", "predictions.csv", "events.csv", "annotated.mp4"})
        with patch("main.VideoSource", side_effect=AssertionError("conflict opened input")):
            with self.assertRaisesRegex(ValueError, "empty directory"):
                main.run(args)
        after = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                 for path in args.out.iterdir()}
        self.assertEqual(after, before)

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
            self.assertTrue(all(row[key] == "" for key in ("x", "y", "w", "h", "feature")))
        self.assertEqual(rows[4]["x"], "180.0")
        self.assertEqual([row["state"] for row in rows[1:5]], ["LOST", "LOST", "LOST", "UNKNOWN"])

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
                        with (args.out / "events.csv").open(encoding="utf-8-sig", newline="") as stream:
                            events = list(csv.DictReader(stream))
                        self.assertEqual([event["event"] for event in events], ["quit"] if action == "quit" else [])
                        if action == "cancel":
                            self.assertIsNone(result["initial_roi"])
                            self.assertFalse((args.out / "annotated.mp4").exists())
                self.assertFalse(source.capture.isOpened())
                if action == "bug":
                    report = json.loads((args.out / "run.json").read_text(encoding="utf-8"))
                    self.assertEqual(report["status"], "failed")
                    self.assertEqual(report["error_type"], "TypeError")
                    self.assertEqual(report["failure_phase"], "tracker_init")
                    self.assertEqual(report["initial_roi"], list(ROI))

    def test_tracker_input_not_drawn_on(self):
        tracker = Mock()
        def update(frame):
            self.assertLess(int(frame[:50].max()), 10)
            return True, ROI
        tracker.update.side_effect = update
        with patch("main.initialize_tracker", return_value=tracker):
            main.run(self.args())
        self.assertEqual(tracker.update.call_count, 11)

    def test_reselect_real_trackers_preserves_frames_time_and_initial_roi(self):
        for task in ("kcf", "csrt"):
            with self.subTest(task=task):
                args = self.args(task, output=task)
                args.no_display = False
                selected = (186, 140, 110, 110)
                def select(window, image, **kwargs):
                    self.assertLess(int(image[:50].max()), 10)
                    image[:] = 255  # A UI implementation must not alter tracker input.
                    return selected
                def initialize(task, frame, roi):
                    self.assertLess(int(frame[:50].max()), 10)
                    return initialize_tracker(task, frame, roi)
                with patch("main.cv2.imshow"), patch("main.cv2.destroyAllWindows"), \
                        patch("main.cv2.getWindowProperty", return_value=1), \
                        patch("main.cv2.waitKey", side_effect=[-1] * 7 + [ord("R")] + [-1] * 4), \
                        patch("main.cv2.selectROI", side_effect=select), \
                        patch("main.initialize_tracker", side_effect=initialize) as init:
                    report = main.run(args)
                self.assertEqual(init.call_count, 2)
                self.assertEqual(init.call_args.args[2], selected)
                self.assertEqual(report["initial_roi"], list(ROI))
                self.assertEqual(report["status"], "completed")
                self.assertEqual(report["decoded_output_frames"], 12)
                rows = self.rows(task)
                self.assertEqual([int(r["frame_idx"]) for r in rows], list(range(12)))
                self.assertEqual([float(r["timestamp_s"]) for r in rows], [i / 15 for i in range(12)])
                self.assertTrue(all(r["state"] == "UNKNOWN" and r["feature"] == "" for r in rows[8:]))
                self.assertTrue(all(math.isfinite(float(r["control_value"])) for r in rows))
                with (args.out / "events.csv").open(encoding="utf-8-sig", newline="") as stream:
                    events = list(csv.DictReader(stream))
                self.assertEqual(len(events), 1)
                self.assertEqual(events[0]["event"], "reset")
                self.assertEqual(events[0]["frame_idx"], "7")
                self.assertEqual([float(events[0][k]) for k in ("roi_x", "roi_y", "roi_w", "roi_h")], list(selected))

    def test_cancel_reselection_keeps_tracker_but_clears_confirmed_motion(self):
        args = self.args()
        args.no_display = False
        tracker = Mock()
        tracker.update.side_effect = [(True, (180 + 20 * i, 140, 120, 120)) for i in range(1, 12)]
        with patch("main.cv2.imshow"), patch("main.cv2.destroyAllWindows"), \
                patch("main.cv2.getWindowProperty", return_value=1), \
                patch("main.cv2.waitKey", side_effect=[-1] * 7 + [ord("r")] + [-1] * 4), \
                patch("main.cv2.selectROI", return_value=(0, 0, 0, 0)), \
                patch("main.initialize_tracker", return_value=tracker) as init:
            report = main.run(args)
        self.assertEqual(init.call_count, 1)
        self.assertEqual(tracker.update.call_count, 11)
        rows = self.rows()
        self.assertEqual(rows[7]["state"], "RIGHT")
        self.assertTrue(all(r["state"] == "UNKNOWN" and not r["feature"] for r in rows[8:]))
        self.assertEqual(report["decoded_output_frames"], 12)
        with (args.out / "events.csv").open(encoding="utf-8-sig", newline="") as stream:
            event, = csv.DictReader(stream)
        self.assertEqual(event["event"], "reset_cancelled")
        self.assertEqual(event["roi_x"], "")

    def test_reselection_failure_records_phase_and_releases_source(self):
        args = self.args()
        args.no_display = False
        source = VideoSource(video=self.video)
        with patch("main.VideoSource", return_value=source), \
                patch("main.cv2.imshow"), patch("main.cv2.destroyAllWindows") as destroy, \
                patch("main.cv2.getWindowProperty", return_value=1), \
                patch("main.cv2.waitKey", return_value=ord("r")), \
                patch("main.cv2.selectROI", return_value=ROI), \
                patch("main.initialize_tracker", side_effect=[Mock(), TypeError("reinit bug")]):
            with self.assertRaisesRegex(TypeError, "reinit bug"):
                main.run(args)
        self.assertFalse(source.capture.isOpened())
        destroy.assert_called_once()
        report = json.loads((args.out / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["failure_phase"], "tracker_reinit")
        self.assertEqual(report["processed_frames"], 1)
        with (args.out / "events.csv").open(encoding="utf-8-sig", newline="") as stream:
            self.assertEqual(list(csv.DictReader(stream)), [])

    def test_eval_loop_ignores_r_without_enabling_formal_diagnostics(self):
        args = self.args()
        args.no_display = False
        # CLI still rejects --eval until controls exist. Exercise its future
        # loop guard directly; this does not make diagnostic output eligible.
        args.eval = True
        with patch("main.cv2.imshow"), patch("main.cv2.destroyAllWindows"), \
                patch("main.cv2.getWindowProperty", return_value=1), \
                patch("main.cv2.waitKey", return_value=ord("R")), \
                patch("main.cv2.selectROI") as select:
            report = main.run(args)
        select.assert_not_called()
        self.assertTrue(report["evaluation_eligible"])
        self.assertEqual(report["processed_frames"], 12)

    def test_camera_repeated_roi_pauses_do_not_warm_history_or_rewrite_time(self):
        args = self.args()
        args.video, args.camera, args.no_display = None, 0, False
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        times = [0.0, 0.5, 10.0, 10.1, 20.0, 20.5]
        source = Mock(is_video=False, fps=30.0, reported_fps=30.0,
                      expected_frames=None, backend="synthetic")
        source.read.side_effect = [(i, t, frame.copy()) for i, t in enumerate(times)]
        tracker = Mock()
        tracker.update.return_value = (True, ROI)
        with patch("main.VideoSource", return_value=source), \
                patch("main.initialize_tracker", return_value=tracker) as init, \
                patch("main.cv2.imshow"), patch("main.cv2.destroyAllWindows"), \
                patch("main.cv2.getWindowProperty", return_value=1), \
                patch("main.cv2.waitKey", side_effect=[-1, ord("r"), -1, ord("R"), -1, ord("q")]), \
                patch("main.cv2.selectROI", side_effect=[ROI, (0, 0, 0, 0)]):
            report = main.run(args)
        rows = self.rows()
        self.assertEqual(init.call_count, 2)
        self.assertEqual([float(r["timestamp_s"]) for r in rows], times)
        self.assertEqual([r["state"] for r in rows], ["UNKNOWN", "STILL", "UNKNOWN", "UNKNOWN", "UNKNOWN", "STILL"])
        self.assertEqual(report["decoded_output_frames"], 6)
        source.release.assert_called_once()
        with (args.out / "events.csv").open(encoding="utf-8-sig", newline="") as stream:
            events = list(csv.DictReader(stream))
        self.assertEqual([e["event"] for e in events], ["reset", "reset_cancelled", "quit"])
        self.assertEqual([e["frame_idx"] for e in events], ["1", "3", "5"])

    def test_invalid_cli_combinations(self):
        base = ["--task", "kcf", "--student", "lilei", "--out", "unused"]
        cases = [[], ["--video", "a", "--camera", "0"], ["--camera", "0", "--no-display"],
                 ["--video", "a", "--no-display"], ["--camera", "-1"],
                 ["--video", "a", "--fps", "nan"], ["--camera", "0", "--fps", "15"],
                 ["--video", "a", "--camera-backend", "auto"], ["--camera", "0", "--eval"]]
        for extra in cases:
            with self.subTest(extra=extra), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as raised:
                    main.parse_args(base + extra)
                self.assertEqual(raised.exception.code, 2)

        # --eval is allowed for video runs and only blocked for cameras.
        self.assertTrue(main.parse_args(base + ["--video", "a", "--eval"]).eval)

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
        report = json.loads((args.out / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["processed_frames"], 0)
        self.assertEqual(report["failure_phase"], "input_open")
        self.assertEqual(report["error_type"], "VideoIOError")
        self.assertIsNone(report["initial_roi"])

    def test_writer_failure_releases_input_and_records_failure(self):
        source = VideoSource(video=self.video)
        with patch("main.VideoSource", return_value=source), \
                patch("result_io.open_writer", side_effect=VideoIOError("writer unavailable")):
            with self.assertRaisesRegex(VideoIOError, "writer unavailable"):
                main.run(self.args())
        self.assertFalse(source.capture.isOpened())
        report = json.loads((self.root / "output/run.json").read_text(encoding="utf-8"))
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["processed_frames"], 0)
        self.assertEqual(report["failure_phase"], "video_open")
        self.assertEqual(report["initial_roi"], list(ROI))

    def test_keyboard_interrupt_releases_and_marks_partial_run(self):
        tracker = Mock()
        tracker.update.side_effect = KeyboardInterrupt
        source = VideoSource(video=self.video)
        with patch("main.VideoSource", return_value=source), \
                patch("main.initialize_tracker", return_value=tracker):
            with self.assertRaises(KeyboardInterrupt):
                main.run(self.args())
        self.assertFalse(source.capture.isOpened())
        report = json.loads((self.root / "output/run.json").read_text(encoding="utf-8"))
        self.assertEqual(report["status"], "interrupted")
        self.assertEqual(report["stop_reason"], "keyboard_interrupt")
        self.assertEqual(report["processed_frames"], 1)
        self.assertEqual(report["failure_phase"], "frame_process")
        self.assertEqual(report["error_type"], "KeyboardInterrupt")
        capture = cv2.VideoCapture(str(self.root / "output/annotated.mp4"))
        try:
            self.assertTrue(capture.read()[0])
            self.assertFalse(capture.read()[0])
        finally:
            capture.release()

    def test_actual_motion_states_rewarm_and_processing_scope(self):
        for task, direction in (("kcf", "RIGHT"), ("csrt", "APPROACH")):
            with self.subTest(task=task):
                config = main.load_config(task)
                config.update(ema_alpha=1.0, confirm_s=0.0)
                config_path = self.root / f"{task} config.json"
                config_path.write_text(json.dumps(config), encoding="utf-8")
                tracker = Mock()
                boxes = [(ROI[0] + 10*i, ROI[1], ROI[2], ROI[3]) if task == "kcf" else
                         (ROI[0], ROI[1], ROI[2] + 6*i, ROI[3] + 6*i) for i in range(1, 12)]
                tracker.update.side_effect = [(i != 7, box) for i, box in enumerate(boxes, 1)]
                ticks = [tick for i in range(11) for tick in (i, i + .002)]
                with patch("main.initialize_tracker", return_value=tracker), \
                        patch("main.perf_counter", side_effect=ticks):
                    report = main.run(self.args(task, task, ("--config", str(config_path))))
                rows = self.rows(task)
                self.assertEqual(rows[5]["state"], direction)
                self.assertEqual(rows[6]["state"], direction)
                self.assertEqual(rows[7]["state"], "LOST")
                self.assertTrue(all(row["state"] == "UNKNOWN" for row in rows[8:]))
                self.assertTrue(all(row["feature"] == "" for row in rows[7:]))
                self.assertEqual(report["config"], config)
                for row in rows[1:]:
                    self.assertAlmostEqual(float(row["processing_ms"]), 2)

    def test_camera_quit_and_disconnect_record_actual_lifecycle(self):
        for disconnected in (False, True):
            name = "disconnect" if disconnected else "camera_quit"
            args = main.parse_args(["--task", "kcf", "--student", "lilei", "--camera", "0",
                                    "--roi", *map(str, ROI), "--out", str(self.root / name)])
            source = Mock(fps=30, reported_fps=30, expected_frames=None, backend="synthetic",
                          is_video=False)
            source.read.side_effect = [(0, 0, np.zeros((480, 640, 3), dtype=np.uint8)),
                                       VideoIOError("Camera read failed")]
            with patch("main.VideoSource", return_value=source), \
                    patch("main.initialize_tracker", return_value=Mock()), \
                    patch("main.cv2.imshow"), patch("main.cv2.destroyAllWindows"), \
                    patch("main.cv2.getWindowProperty", return_value=1), \
                    patch("main.cv2.waitKey", return_value=-1 if disconnected else ord("q")):
                if disconnected:
                    with self.assertRaisesRegex(VideoIOError, "Camera read failed"):
                        main.run(args)
                else:
                    main.run(args)
            source.release.assert_called_once()
            report = json.loads((args.out / "run.json").read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "failed" if disconnected else "completed")
            self.assertEqual(report["processed_frames"], 1)
            self.assertEqual(report["camera_index"], 0)
            self.assertIsNone(report["clean_id"])
            if disconnected:
                self.assertEqual(report["failure_phase"], "input_read")
                self.assertEqual(report["error_message"], "Camera read failed")
            else:
                self.assertEqual(report["stop_reason"], "quit")
                self.assertEqual(report["decoded_output_frames"], 1)

    def test_output_finalize_failure_preserves_roi_config_and_failure(self):
        with patch("result_io.verify_video", side_effect=VideoIOError("decode mismatch")):
            with self.assertRaisesRegex(VideoIOError, "decode mismatch"):
                main.run(self.args())
        report = json.loads((self.root / "output/run.json").read_text(encoding="utf-8"))
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["stop_reason"], "output_finalize_failed")
        self.assertEqual(report["failure_phase"], "output_finalize")
        self.assertEqual(report["initial_roi"], list(ROI))
        self.assertEqual(report["processed_frames"], 12)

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
