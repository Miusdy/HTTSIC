"""结果的契约测试：predictions.csv、events.csv、run.json 与 --variant。

只用合成素材，不涉及任何人手录制的实验数据。
"""

import csv
from contextlib import redirect_stderr
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import cv2
import numpy as np

import main
import result_io
import synthetic


ROI = tuple(v * 2 for v in synthetic.initial_roi())   # 源 320x240 -> resize_width=640
PREDICTION_HEADER = [
    "frame_idx", "timestamp_s", "tracker_ok", "bbox_valid", "x", "y", "w", "h",
    "feature", "state", "control_value", "processing_ms",
]
EVENT_HEADER = ["frame_idx", "timestamp_s", "event", "roi_x", "roi_y", "roi_w", "roi_h"]


def read_csv(path, encoding="utf-8-sig"):
    with Path(path).open(encoding=encoding, newline="") as stream:
        reader = csv.DictReader(stream)
        return reader.fieldnames, list(reader)


class ResultTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="httsic synthetic results ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.video = self.root / "synthetic input.mp4"
        synthetic.write(self.video)

    def args(self, output="output", extra=()):
        return main.parse_args([
            "--task", "kcf", "--student", "lilei", "--video", str(self.video),
            "--roi", *map(str, ROI), "--no-display", "--out", str(self.root / output), *extra])

    def test_predictions_header_and_first_frame_semantics(self):
        report = main.run(self.args())
        self.assertEqual(report["processed_frames"], synthetic.COUNT)
        fields, rows = read_csv(self.root / "output" / "predictions.csv")
        self.assertEqual(fields, PREDICTION_HEADER)
        self.assertEqual(len(rows), synthetic.COUNT)
        # 首帧已用于 init：tracker_ok 为空、状态 UNKNOWN、特征与耗时留空。
        first = rows[0]
        self.assertEqual(first["frame_idx"], "0")
        self.assertEqual(first["tracker_ok"], "")
        self.assertEqual(first["bbox_valid"], "1")
        self.assertEqual(first["state"], "UNKNOWN")
        self.assertEqual(first["feature"], "")
        self.assertEqual(first["processing_ms"], "")
        # 首帧坐标就是初始 ROI，不随跟踪器更新。
        self.assertEqual([float(first[key]) for key in ("x", "y", "w", "h")],
                         list(map(float, ROI)))
        for row in rows[1:]:
            self.assertEqual(row["tracker_ok"], "1")
            self.assertIn(row["state"], ("LEFT", "RIGHT", "STILL", "UNKNOWN", "LOST"))
            self.assertNotEqual(row["processing_ms"], "")

    def test_control_value_stays_empty_until_widgets_land(self):
        # control_value 属 M2 的 widgets（徐文杰），接入前必须是空列而不是 0。
        main.run(self.args())
        _, rows = read_csv(self.root / "output" / "predictions.csv")
        self.assertTrue(all(row["control_value"] == "" for row in rows))

    def test_events_file_is_header_only_without_reset(self):
        main.run(self.args())
        fields, rows = read_csv(self.root / "output" / "events.csv")
        self.assertEqual(fields, EVENT_HEADER)
        self.assertEqual(rows, [])

    def test_run_json_records_variant_and_matches_config(self):
        report = main.run(self.args())
        with (self.root / "output" / "run.json").open(encoding="utf-8") as stream:
            meta = json.load(stream)
        self.assertEqual(meta["schema_version"], result_io.SCHEMA_VERSION)
        self.assertEqual(meta["variant"], "improved")
        self.assertEqual(meta["student"], "lilei")
        self.assertEqual(meta["task"], "kcf")
        self.assertEqual(meta["initial_roi"], list(ROI))
        self.assertEqual(meta["processed_frames"], synthetic.COUNT)
        self.assertEqual(meta["decoded_output_frames"], synthetic.COUNT)
        self.assertEqual(meta["status"], "completed")
        self.assertEqual(meta["stop_reason"], "eof")
        # run.json 是 roadmap 4.5 的契约文件；m1_run.json 保留上游诊断字段。
        self.assertEqual(report["variant"], "improved")
        self.assertFalse((self.root / "output" / "tracked.mp4").exists())

    def test_baseline_variant_overrides_only_two_fields(self):
        improved = main.load_config("kcf")
        baseline = main.load_config("kcf", None, "baseline")
        self.assertEqual(baseline["ema_alpha"], 1.0)
        self.assertEqual(baseline["confirm_s"], 0.0)
        for name in ("window_s", "eval_warmup_s", "dx_threshold", "resize_width"):
            self.assertEqual(baseline[name], improved[name], name)
        # 覆盖后的组合必须仍然通过 validate_motion_config。
        main.run(self.args(output="baseline", extra=("--variant", "baseline")))
        with (self.root / "baseline" / "run.json").open(encoding="utf-8") as stream:
            self.assertEqual(json.load(stream)["variant"], "baseline")

    def test_unknown_variant_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unknown variant"):
            main.load_config("kcf", None, "fastest")

    def test_reset_and_cancel_write_events(self):
        for action, expected in (("reset", ["reset", "quit"]),
                                 ("cancel", ["reset_cancelled", "quit"])):
            with self.subTest(action=action):
                tracker = Mock()
                tracker.update.return_value = (True, ROI)
                # 第 3 帧按下 R，随后第 4 帧按 Q 退出。
                keys = [255, 255, ord("r"), ord("q")]
                selection = (200, 160, 80, 80) if action == "reset" else (0, 0, 0, 0)
                args = self.args(output=action)
                args.no_display = False
                with patch("main.initialize_tracker", return_value=tracker), \
                        patch("main.cv2.imshow"), patch("main.cv2.destroyAllWindows"), \
                        patch("main.cv2.getWindowProperty", return_value=1), \
                        patch("main.cv2.waitKey", side_effect=keys), \
                        patch("main.cv2.selectROI", return_value=selection):
                    main.run(args)
                _, events = read_csv(self.root / action / "events.csv")
                self.assertEqual([row["event"] for row in events], expected)
                reset_row = events[0]
                if action == "reset":
                    self.assertEqual([int(reset_row[key]) for key in
                                      ("roi_x", "roi_y", "roi_w", "roi_h")], [200, 160, 80, 80])
                else:
                    # 取消不记录新 ROI，旧跟踪器继续使用。
                    self.assertEqual(reset_row["roi_w"], "")

    def test_eval_mode_refuses_reselection_and_wrong_pairing(self):
        # --eval 只对 video 生效；student 与 task 必须匹配。
        with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
            main.parse_args(["--task", "csrt", "--student", "lilei", "--video", "a",
                             "--out", "o", "--eval"])
        args = self.args(output="eval", extra=("--eval",))
        args.no_display = False
        tracker = Mock()
        tracker.update.return_value = (True, ROI)
        with patch("main.initialize_tracker", return_value=tracker), \
                patch("main.cv2.imshow"), patch("main.cv2.destroyAllWindows"), \
                patch("main.cv2.getWindowProperty", return_value=1), \
                patch("main.cv2.waitKey", side_effect=[ord("r"), ord("q")]), \
                patch("main.cv2.selectROI",
                      side_effect=AssertionError("evaluation must not reselect")):
            main.run(args)
        _, events = read_csv(self.root / "eval" / "events.csv")
        self.assertEqual([row["event"] for row in events], ["quit"])

    def test_bbox_valid_matches_raw_boxes_but_coords_stay_empty_on_failure(self):
        # tracker 报失败但返回几何合法的框：bbox_valid 只表几何有效性，
        # 必须与 raw_boxes.csv 一致；坐标是否落盘另由 tracker_ok 决定。
        tracker = Mock()
        tracker.update.return_value = (False, ROI)
        args = self.args(output="failed-api")
        with patch("main.initialize_tracker", return_value=tracker):
            main.run(args)
        _, pred = read_csv(self.root / "failed-api" / "predictions.csv")
        _, raw = read_csv(self.root / "failed-api" / "raw_boxes.csv")
        self.assertEqual(pred[0]["bbox_valid"], "1")     # 首帧 ROI 合法
        for index in (1, 2, len(pred) - 1):
            self.assertEqual(pred[index]["tracker_ok"], "0")
            self.assertEqual(pred[index]["bbox_valid"], "1", "geometry stays valid")
            self.assertEqual(raw[index]["bbox_valid"], "1", "must match raw_boxes")
            for key in ("x", "y", "w", "h"):
                self.assertEqual(pred[index][key], "", "coords must stay empty")
            self.assertEqual(pred[index]["state"], "LOST")

    def test_initial_roi_cancelled_still_writes_events_header(self):
        # 初始选区被取消时，events.csv 仍应存在且只含表头。
        args = main.parse_args([
            "--task", "kcf", "--student", "lilei", "--video", str(self.video),
            "--out", str(self.root / "roi-cancel")])
        with patch("main.cv2.imshow"), patch("main.cv2.destroyAllWindows"), \
                patch("main.cv2.selectROI", return_value=(0, 0, 0, 0)):
            report = main.run(args)
        self.assertEqual(report["status"], "interrupted")
        self.assertEqual(report["stop_reason"], "roi_cancelled")
        events_path = self.root / "roi-cancel" / "events.csv"
        self.assertTrue(events_path.exists(), "events.csv must exist even with zero events")
        fields, rows = read_csv(events_path)
        self.assertEqual(fields, EVENT_HEADER)
        self.assertEqual(rows, [])


class SyntheticTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="httsic synthetic gen ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_file_name_must_declare_synthetic(self):
        with self.assertRaisesRegex(ValueError, "synthetic"):
            synthetic.write(self.root / "training input.avi")

    def test_frames_are_bounded_and_roi_tracks_object(self):
        for index, frame in enumerate(synthetic.frames()):
            self.assertEqual(frame.shape, (synthetic.HEIGHT, synthetic.WIDTH, 3))
            side, _ = synthetic.object_size(index, synthetic.COUNT)
            x, y = synthetic.object_origin(index, synthetic.COUNT, synthetic.WIDTH,
                                           synthetic.HEIGHT, side)
            self.assertTrue(0 <= x and x + side <= synthetic.WIDTH)
            self.assertTrue(0 <= y and y + side <= synthetic.HEIGHT)
        roi = synthetic.initial_roi()
        self.assertEqual(len(roi), 4)
        self.assertGreater(roi[2], 0)
        self.assertGreater(roi[3], 0)

    def test_object_grows_in_the_second_half(self):
        first_side, _ = synthetic.object_size(0, synthetic.COUNT)
        last_side, _ = synthetic.object_size(synthetic.COUNT - 1, synthetic.COUNT)
        self.assertGreater(last_side, first_side)

    def test_written_video_matches_declared_fps_and_count(self):
        path = self.root / "synthetic clip.avi"
        synthetic.write(path)
        capture = cv2.VideoCapture(str(path))
        try:
            self.assertAlmostEqual(capture.get(cv2.CAP_PROP_FPS), synthetic.FPS, delta=0.5)
            frames = 0
            while capture.read()[0]:
                frames += 1
        finally:
            capture.release()
        self.assertEqual(frames, synthetic.COUNT)


class ResultIoTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="httsic synthetic io ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_non_finite_values_become_null_not_nan(self):
        path = self.root / "run.json"
        result_io.write_json(path, {"value": float("nan"), "nested": [float("inf"), 1.5]})
        text = path.read_text(encoding="utf-8")
        self.assertNotIn("NaN", text)
        self.assertNotIn("Infinity", text)
        payload = json.loads(text)
        self.assertIsNone(payload["value"])
        self.assertEqual(payload["nested"], [None, 1.5])

    def test_output_conflict_is_a_value_error(self):
        out = self.root / "output"
        out.mkdir()
        (out / "keep.txt").write_text("user data", encoding="utf-8")
        # 沿用上游 M1 的 ValueError 契约，调用方按此捕获。
        with self.assertRaises(ValueError):
            result_io.prepare_output_dir(out)
        self.assertEqual((out / "keep.txt").read_text(encoding="utf-8"), "user data")

    def test_empty_existing_directory_is_accepted(self):
        out = self.root / "output"
        out.mkdir()
        self.assertEqual(result_io.prepare_output_dir(out), out)

    def test_prediction_writer_round_trip(self):
        path = self.root / "predictions.csv"
        with result_io.PredictionWriter(path) as writer:
            writer.write(frame_idx=0, timestamp_s=0.0, tracker_ok=None, bbox_valid=True,
                         bbox=(10.0, 20.0, 30.0, 40.0), feature=None, state="UNKNOWN",
                         control_value=None, processing_ms=None)
            writer.write(frame_idx=1, timestamp_s=0.5, tracker_ok=True, bbox_valid=True,
                         bbox=(11.0, 20.0, 30.0, 40.0), feature=0.0123456789,
                         state="RIGHT", control_value=0.0, processing_ms=3.5)
        rows = result_io.read_predictions(path)
        self.assertEqual(len(rows), 2)
        # read_predictions 返回原始字符串行；空单元格代表 None。
        self.assertEqual(rows[0]["tracker_ok"], "")
        self.assertEqual(rows[0]["feature"], "")
        self.assertEqual(rows[0]["processing_ms"], "")
        self.assertEqual(rows[0]["state"], "UNKNOWN")
        self.assertEqual(rows[1]["tracker_ok"], "1")
        # _cell 只保留 6 位有效小数，便于人读且不引入浮点噪声。
        self.assertAlmostEqual(float(rows[1]["feature"]), 0.0123456789, places=6)
        self.assertEqual(rows[1]["state"], "RIGHT")
        self.assertEqual(rows[1]["control_value"], "0.0")

    def test_float_cells_preserve_full_double_precision(self):
        # 评估要用 CSV 里的 timestamp_s 与 feature 复算预热边界和阈值判定，
        # 截断小数会改变评分帧集合与分类结果，因此必须双精度往返。
        for value in (0.020000000000000004, 1.0 / 3.0, 1e-17, 0.1 + 0.2, 1e300):
            self.assertEqual(float(result_io._cell(value)), value, repr(value))
        self.assertEqual(result_io._cell(0.0), "0.0")
        self.assertEqual(result_io._cell(None), "")
        self.assertEqual(result_io._cell(float("nan")), "")
        self.assertEqual(result_io._cell(float("inf")), "")


if __name__ == "__main__":
    unittest.main()
