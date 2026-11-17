"""Synthetic storage checks, not personal videos or course experiment results."""

import csv
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import numpy as np

from main import load_config
from result_io import EVENT_FIELDS, PREDICTION_FIELDS, ResultWriter, make_run_metadata
from video_io import VideoIOError, verify_video


class ResultIOTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="httsic synthetic results ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.frame = np.zeros((48, 64, 3), dtype=np.uint8)

    def metadata(self, task="kcf", codec="mp4v"):
        config = load_config(task)
        config.update(video_codec=codec, video_extension=".avi" if codec == "MJPG" else ".mp4")
        metadata = make_run_metadata(student="lilei", task=task, config=config,
                                     video=Path("synthetic input.avi"))
        metadata.update(purpose="synthetic_storage_test", source_fps=10, initial_roi=[4, 4, 20, 20])
        return metadata

    def row(self, index=0, **changes):
        row = dict(frame_idx=index, timestamp_s=index / 10, tracker_ok=None if index == 0 else 1,
                   bbox_valid=1, x=4, y=4, w=20, h=20, feature=None,
                   state="UNKNOWN", control_value=0.5, processing_ms=None if index == 0 else 2.0)
        row.update(changes)
        return row

    def read_report(self, output="out"):
        return json.loads((self.root / output / "run.json").read_text(encoding="utf-8"))

    def read_csv(self, filename, output="out"):
        path = self.root / output / filename
        self.assertTrue(path.read_bytes().startswith(b"\xef\xbb\xbf"))
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            return reader.fieldnames, list(reader)

    def test_both_codecs_preserve_all_states_and_empty_fields(self):
        for task, codec in (("kcf", "mp4v"), ("csrt", "MJPG")):
            with self.subTest(task=task), ResultWriter(self.root / task, self.metadata(task, codec)) as result:
                self.assertEqual(self.read_report(task)["status"], "running")
                result.open_video((64, 48), 10)
                result.write_frame(self.row(control_value=45 if task == "csrt" else 0.5), self.frame)
                result.write_frame(self.row(1, tracker_ok=0, state="LOST", x=None, y=None,
                                            w=None, h=None), self.frame)
                result.write_frame(self.row(2, tracker_ok=True, bbox_valid=False, state="LOST", x=None, y=None,
                                            w=None, h=None), self.frame)
                result.write_frame(self.row(3), self.frame)
                result.write_frame(self.row(4, state="STILL", feature=0.0), self.frame)
                result.finish("completed", "eof")
            fields, rows = self.read_csv("predictions.csv", task)
            self.assertEqual(fields, list(PREDICTION_FIELDS))
            self.assertEqual([int(r["frame_idx"]) for r in rows], list(range(5)))
            self.assertEqual([float(r["timestamp_s"]) for r in rows], [0, .1, .2, .3, .4])
            self.assertEqual(rows[0]["tracker_ok"], "")
            self.assertEqual(rows[0]["processing_ms"], "")
            self.assertEqual((rows[1]["tracker_ok"], rows[1]["bbox_valid"]), ("0", "1"))
            self.assertEqual((rows[2]["tracker_ok"], rows[2]["bbox_valid"]), ("1", "0"))
            self.assertTrue(all(rows[i][key] == "" for i in (1, 2)
                                for key in ("x", "y", "w", "h", "feature")))
            self.assertEqual(self.read_csv("events.csv", task), (list(EVENT_FIELDS), []))
            report = self.read_report(task)
            self.assertEqual(report["processed_frames"], 5)
            self.assertEqual(report["decoded_output_frames"], 5)
            self.assertEqual(report["output_size"], [64, 48])
            self.assertEqual(report["status"], "completed")

    def test_metadata_snapshot_unicode_null_and_unavailable_git(self):
        with patch("result_io.subprocess.run", side_effect=FileNotFoundError):
            metadata = self.metadata()
        metadata["notes"] = {"说明": "仅合成验证", "unavailable": float("nan"), "other": float("inf")}
        with ResultWriter(self.root / "out", metadata) as result:
            metadata["config"]["ema_alpha"] = .9
            result.finish("interrupted", "roi_cancelled")
        report = self.read_report()
        self.assertEqual(report["config"]["ema_alpha"], .4)
        self.assertEqual(report["clean_id"], "synthetic input")
        self.assertEqual(report["initial_roi"], [4, 4, 20, 20])
        self.assertEqual(report["notes"], {"说明": "仅合成验证", "unavailable": None, "other": None})
        self.assertIsNone(report["code_commit"])
        for key in ("python_version", "opencv_version", "numpy_version", "windows_version", "started_at"):
            self.assertTrue(report[key])
        self.assertEqual(self.read_csv("predictions.csv"), (list(PREDICTION_FIELDS), []))
        self.assertFalse((self.root / "out/annotated.mp4").exists())

    def test_events_and_early_quit(self):
        with ResultWriter(self.root / "out", self.metadata()) as result:
            result.open_video((64, 48), 10)
            result.write_frame(self.row(), self.frame)
            result.write_event(0, 0, "reset", (5, 6, 20, 22))
            result.write_event(0, 0, "reset_cancelled")
            result.write_event(0, 0, "quit")
            for args in ((1, 0, "quit"), (0, 0, "unknown"), (0, 0, "reset"),
                         (0, 0, "quit", (5, 6, 20, 22))):
                with self.assertRaises(ValueError):
                    result.write_event(*args)
            result.finish("interrupted", "quit")
        fields, rows = self.read_csv("events.csv")
        self.assertEqual(fields, list(EVENT_FIELDS))
        self.assertEqual([r["event"] for r in rows], ["reset", "reset_cancelled", "quit"])
        self.assertEqual(rows[0]["roi_h"], "22")
        self.assertTrue(all(rows[1][key] == "" for key in EVENT_FIELDS[3:]))
        self.assertEqual(self.read_report()["decoded_output_frames"], 1)

    def test_conflicts_do_not_touch_existing_files(self):
        output = self.root / "out"
        output.mkdir()
        marker = output / "run.json"
        marker.write_text("existing data", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "empty directory"):
            with ResultWriter(output, self.metadata()):
                self.fail("Opened nonempty output")
        self.assertEqual(marker.read_text(encoding="utf-8"), "existing data")
        self.assertEqual(list(output.iterdir()), [marker])

    def test_invalid_rows_rejected_before_any_video_write(self):
        writer = Mock()
        with patch("result_io.open_writer", return_value=writer), \
                ResultWriter(self.root / "out", self.metadata()) as result:
            result.open_video((64, 48), 10)
            for row in (self.row(1), self.row(state="RIGHT"), self.row(tracker_ok=1),
                        self.row(x=float("nan")), self.row(feature=0),
                        self.row(control_value=None), self.row(timestamp_s=-1)):
                with self.subTest(row=row), self.assertRaises(ValueError):
                    result.write_frame(row, self.frame)
            with self.assertRaises(ValueError):
                result.write_frame(self.row(), self.frame[:20])
            writer.write.assert_not_called()
            result.finish("failed", "synthetic_validation_test")
        writer.release.assert_called_once()

    def test_missing_duplicate_and_bad_lost_rows_rejected(self):
        with ResultWriter(self.root / "out", self.metadata()) as result:
            result.open_video((64, 48), 10)
            result.write_frame(self.row(), self.frame)
            for row in (self.row(), self.row(2), self.row(1, tracker_ok=None),
                        self.row(1, tracker_ok=0), self.row(1, state="LOST"),
                        self.row(1, state="AWAY", feature=.1), self.row(1, processing_ms=float("inf"))):
                with self.subTest(row=row), self.assertRaises(ValueError):
                    result.write_frame(row, self.frame)
            result.write_frame(self.row(1), self.frame)
            with self.assertRaises(ValueError):
                result.write_frame(self.row(2, timestamp_s=.05), self.frame)
            result.finish("completed", "eof")
        self.assertEqual(len(self.read_csv("predictions.csv")[1]), 2)

    def test_exception_and_keyboard_interrupt_release_and_propagate(self):
        for exception, status, reason in ((TypeError("bug"), "failed", "exception"),
                                           (KeyboardInterrupt(), "interrupted", "keyboard_interrupt")):
            name = status
            with self.subTest(status=status), self.assertRaises(type(exception)):
                with ResultWriter(self.root / name, self.metadata()) as result:
                    result.open_video((64, 48), 10)
                    result.write_frame(self.row(), self.frame)
                    raise exception
            report = self.read_report(name)
            self.assertEqual((report["status"], report["stop_reason"]), (status, reason))
            self.assertEqual(verify_video(self.root / name / "annotated.mp4", 1, (64, 48), 10), 1)
            self.assertEqual(len(self.read_csv("predictions.csv", name)[1]), 1)

    def test_writer_open_and_decode_failures_cannot_complete(self):
        with patch("result_io.open_writer", side_effect=VideoIOError("open failure")):
            with self.assertRaises(VideoIOError):
                with ResultWriter(self.root / "open", self.metadata()) as result:
                    result.open_video((64, 48), 10)
        self.assertEqual(self.read_report("open")["status"], "failed")
        with patch("result_io.verify_video", side_effect=VideoIOError("decode mismatch")):
            with self.assertRaisesRegex(VideoIOError, "decode mismatch"):
                with ResultWriter(self.root / "decode", self.metadata()) as result:
                    result.open_video((64, 48), 10)
                    result.write_frame(self.row(), self.frame)
                    result.finish("completed", "eof")
        self.assertEqual(self.read_report("decode")["stop_reason"], "output_finalize_failed")

    def test_empty_or_unfinished_run_never_completed(self):
        with ResultWriter(self.root / "out", self.metadata()) as result:
            with self.assertRaises(ValueError):
                result.finish("completed", "eof")
        self.assertEqual(self.read_report()["status"], "interrupted")
        self.assertEqual(self.read_report()["stop_reason"], "not_finalized")

    def test_video_write_error_does_not_append_prediction_or_swallow_error(self):
        writer = Mock()
        writer.write.side_effect = VideoIOError("write failed")
        with patch("result_io.open_writer", return_value=writer):
            with self.assertRaisesRegex(VideoIOError, "write failed"):
                with ResultWriter(self.root / "out", self.metadata()) as result:
                    result.open_video((64, 48), 10)
                    result.write_frame(self.row(), self.frame)
        writer.release.assert_called_once()
        self.assertEqual(self.read_report()["processed_frames"], 0)
        self.assertEqual(self.read_report()["status"], "failed")
        self.assertEqual(self.read_csv("predictions.csv")[1], [])

    def test_video_quit_not_completed_but_camera_quit_can_complete(self):
        for camera in (False, True):
            metadata = self.metadata()
            if camera:
                metadata.update(input_path=None, clean_id=None, camera_index=0)
            with ResultWriter(self.root / str(camera), metadata) as result:
                result.open_video((64, 48), 10)
                result.write_frame(self.row(), self.frame)
                if camera:
                    result.finish("completed", "quit")
                else:
                    with self.assertRaises(ValueError):
                        result.finish("completed", "quit")
                    result.finish("interrupted", "quit")
            self.assertEqual(self.read_report(str(camera))["status"], "completed" if camera else "interrupted")

    def test_missing_controls_only_allowed_in_explicit_diagnostic_profile(self):
        metadata = self.metadata()
        metadata.update(output_profile="motion_diagnostic", control_available=False)
        with self.assertRaises(ValueError):
            ResultWriter(self.root / "invalid", metadata)
        metadata["evaluation_eligible"] = False
        with ResultWriter(self.root / "out", metadata) as result:
            result.open_video((64, 48), 10)
            with self.assertRaisesRegex(ValueError, "unavailable control_value"):
                result.write_frame(self.row(), self.frame)
            result.write_frame(self.row(control_value=None), self.frame)
            result.finish("completed", "eof")
        self.assertEqual(self.read_csv("predictions.csv")[1][0]["control_value"], "")
        self.assertFalse(self.read_report()["evaluation_eligible"])


if __name__ == "__main__":
    unittest.main()
