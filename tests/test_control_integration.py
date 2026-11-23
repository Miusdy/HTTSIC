"""Control integration checks (M2.3). Synthetic footage, no camera, no hand labels."""

import csv
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

import main


ROI = (20, 180, 120, 120)


def write_panning_video(path, count=24, fps=15):
    """A textured square slides right, which should drive the slider upward."""
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), fps, (640, 480))
    try:
        if not writer.isOpened():
            raise RuntimeError("Synthetic fixture writer unavailable")
        texture = np.random.default_rng(42).integers(30, 256, (120, 120, 3), dtype=np.uint8)
        for index in range(count):
            frame = np.zeros((480, 640, 3), dtype=np.uint8)
            x = ROI[0] + index * 3
            frame[ROI[1]:ROI[1] + 120, x:x + 120] = texture
            writer.write(frame)
    finally:
        writer.release()


class ControlIntegrationTests(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory(prefix="httsic control test ")
        self.addCleanup(self._temp.cleanup)
        self.root = Path(self._temp.name)
        self.video = self.root / "synthetic control.avi"
        write_panning_video(self.video)

    def args(self, task="kcf", output="out", extra=()):
        return main.parse_args([
            "--task", task, "--student", "lilei", "--video", str(self.video),
            "--roi", *map(str, ROI), "--no-display", "--out", str(self.root / output), *extra])

    def rows(self, output="out"):
        with (self.root / output / "predictions.csv").open(encoding="utf-8-sig", newline="") as stream:
            return list(csv.DictReader(stream))

    def events(self, output="out"):
        with (self.root / output / "events.csv").open(encoding="utf-8-sig", newline="") as stream:
            return list(csv.DictReader(stream))

    def values(self, output="out"):
        return [float(row["control_value"]) for row in self.rows(output)]

    # ---- control value contract -------------------------------------

    def test_first_frame_carries_the_initial_value(self):
        for task, expected in (("kcf", 0.5), ("csrt", 45.0)):
            with self.subTest(task=task):
                main.run(self.args(task, task))
                self.assertAlmostEqual(self.values(task)[0], expected)

    def test_every_frame_carries_a_finite_value_in_range(self):
        for task, (low, high) in (("kcf", (0.0, 1.0)), ("csrt", (20.0, 90.0))):
            with self.subTest(task=task):
                main.run(self.args(task, task))
                values = self.values(task)
                self.assertEqual(len(values), len(self.rows(task)))
                self.assertTrue(all(math.isfinite(value) for value in values))
                self.assertTrue(all(low <= value <= high for value in values))

    def test_slider_follows_a_rightward_pan(self):
        main.run(self.args("kcf", "pan"))
        values = self.values("pan")
        self.assertGreater(values[-1], values[0], "RIGHT should raise the slider")
        self.assertLessEqual(values[-1], 1.0)

    def test_control_is_frozen_during_unknown_frames(self):
        main.run(self.args("kcf", "unknown"))
        rows = self.rows("unknown")
        unknown_values = [float(row["control_value"]) for row in rows
                          if row["state"] == "UNKNOWN"]
        self.assertTrue(unknown_values, "fixture should start with UNKNOWN frames")
        self.assertEqual(len(set(unknown_values)), 1, "UNKNOWN must not move the control")

    def test_run_metadata_advertises_controls(self):
        report = main.run(self.args("kcf", "meta"))
        self.assertEqual(report["output_profile"], "interactive_control")
        self.assertTrue(report["control_available"])
        self.assertTrue(report["evaluation_eligible"])
        self.assertEqual(report["pending_components"], [])

    # ---- R reselection ----------------------------------------------

    def test_processing_timing_includes_control_but_excludes_drawing(self):
        clock = [0.0]
        update = main.widgets.update_control
        draw = main.overlay.draw_overlay
        metrics = []

        def timed_update(*args):
            clock[0] += 0.050
            return update(*args)

        def timed_draw(*args):
            metrics.append(args[3])
            clock[0] += 0.200
            return draw(*args)

        with patch.object(main, 'perf_counter', side_effect=lambda: clock[0]), \
                patch.object(main.widgets, 'update_control', side_effect=timed_update), \
                patch.object(main.overlay, 'draw_overlay', side_effect=timed_draw):
            report = main.run(self.args(output='timing'))
        rows = self.rows('timing')
        self.assertEqual(rows[0]['processing_ms'], '')
        self.assertIsNone(metrics[0]['fps'])
        self.assertEqual(report['source_fps'], 15)
        self.assertEqual(report['write_fps'], 15)
        for row, metric in zip(rows[1:], metrics[1:]):
            self.assertAlmostEqual(float(row['processing_ms']), 50)
            self.assertAlmostEqual(metric['fps'], 20)
            self.assertAlmostEqual(float(row['timestamp_s']), int(row['frame_idx']) / 15)

    def test_zero_processing_time_does_not_report_infinite_fps(self):
        with patch.object(main, 'perf_counter', return_value=0), \
                patch.object(main.overlay, 'draw_overlay', wraps=main.overlay.draw_overlay) as draw:
            main.run(self.args(output='zero-timing'))
        self.assertTrue(all(call.args[3]['fps'] is None for call in draw.call_args_list))

    def _run_with_keys(self, task, output, keys, roi_result, extra=()):
        args = self.args(task, output, extra)
        args.no_display = False
        with patch("main.cv2.imshow"), patch("main.cv2.destroyAllWindows"), \
                patch("main.cv2.getWindowProperty", return_value=1), \
                patch("main.cv2.waitKey", side_effect=keys), \
                patch("main.cv2.selectROI", return_value=roi_result):
            return main.run(args)

    def test_cancelled_reselection_writes_event_and_keeps_control(self):
        keys = [ord("r"), ord("q")]
        report = self._run_with_keys("kcf", "cancel", keys,
                                     (0, 0, 0, 0))
        self.assertEqual(report["status"], "interrupted")
        written = [row["event"] for row in self.events("cancel")]
        self.assertEqual(written, ["reset_cancelled", "quit"])

        # The tracker and the control value survive; only the history restarts.
        values = self.values("cancel")
        self.assertTrue(all(math.isfinite(value) for value in values))
        self.assertEqual(self.rows("cancel")[1]["state"], "UNKNOWN")

    def test_successful_reselection_writes_event_with_roi(self):
        keys = [ord("r"), ord("q")]
        report = self._run_with_keys("kcf", "reset", keys,
                                     (30, 190, 120, 120))
        self.assertEqual(report["status"], "interrupted")
        events = self.events("reset")
        self.assertEqual([row["event"] for row in events], ["reset", "quit"])
        self.assertEqual([float(events[0][key]) for key in
                          ("roi_x", "roi_y", "roi_w", "roi_h")], [30.0, 190.0, 120.0, 120.0])
        # The initial ROI stays as the first selection, not the reselection.
        self.assertEqual(report["initial_roi"], list(ROI))

    def test_reselection_restarts_the_motion_history(self):
        keys = [ord("r"), ord("q")]
        self._run_with_keys("kcf", "restart", keys, (30, 190, 120, 120))
        rows = self.rows("restart")
        # The frame after the reselection cannot act on the previous history.
        self.assertEqual(rows[1]["state"], "UNKNOWN")

    def test_evaluation_mode_ignores_the_reset_key(self):
        args = self.args("kcf", "eval", ("--eval",))
        args.no_display = False
        with patch("main.cv2.imshow"), patch("main.cv2.destroyAllWindows"), \
                patch("main.cv2.getWindowProperty", return_value=1), \
                patch("main.cv2.waitKey", side_effect=[ord("r"), ord("q")]), \
                patch("main.cv2.selectROI",
                      side_effect=AssertionError("--eval must not reselect")):
            report = main.run(args)
        self.assertEqual(report["status"], "interrupted")
        self.assertEqual([row["event"] for row in self.events("eval")], ["quit"])


if __name__ == "__main__":
    unittest.main()
