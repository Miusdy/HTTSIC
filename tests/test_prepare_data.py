"""Temporary synthetic cleaning fixtures, never personal course footage."""
import csv
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import cv2
import numpy as np

import prepare_data as cleaning
from video_io import VideoIOError, VideoSource


class CleaningTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="httsic synthetic cleaning ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.personal = self.root / "data/lilei"
        self.raw = self.personal / "raw/synthetic.avi"
        self.raw.parent.mkdir(parents=True)
        writer = cv2.VideoWriter(str(self.raw), cv2.VideoWriter_fourcc(*"MJPG"), 10, (80, 60))
        self.assertTrue(writer.isOpened())
        try:
            for i in range(10):
                writer.write(np.full((60, 80, 3), i * 20, dtype=np.uint8))
        finally:
            writer.release()
        self.digest = self.raw.read_bytes()
        row = dict.fromkeys(cleaning.MANIFEST_FIELDS, "")
        row.update(raw_id="synthetic", owner="lilei", path="data/lilei/raw/synthetic.avi",
                   condition="challenge", split="test", fps="999", frame_count="999", width="999")
        self.manifest = self.personal / "manifest.csv"
        self.write(self.manifest, cleaning.MANIFEST_FIELDS, [row])
        self.plan = self.personal / "cleaning_plan.csv"
        self.log = self.personal / "cleaning_log.csv"

    def write(self, path, fields, rows):
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)

    def job(self, operation="trim_resize", clean_id="synthetic_trim", start="0.2", end="0.5"):
        return dict(raw_id="synthetic", clean_id=clean_id, start_s=start, end_s=end,
                    operation=operation, reason="synthetic：去除准备阶段，保留挑战内容")

    def run_plan(self, rows):
        self.write(self.plan, cleaning.PLAN_FIELDS, rows)
        return cleaning.prepare("lilei", self.plan, root=self.root)

    def test_trim_copy_exclude_actual_values_and_raw_unchanged(self):
        self.assertEqual(self.run_plan([self.job(), self.job("copy", "synthetic_copy", "", ""),
                                       self.job("exclude", "synthetic_excluded", "", "")]), 3)
        rows = cleaning.read_csv(self.log, cleaning.LOG_FIELDS)
        self.assertEqual([r["status"] for r in rows], ["completed", "completed", "excluded"])
        self.assertEqual([r["output_frames"] for r in rows], ["3", "10", "0"])
        self.assertEqual((rows[0]["output_width"], rows[0]["output_height"]), ("640", "480"))
        self.assertEqual((rows[1]["output_width"], rows[1]["output_height"]), ("80", "60"))
        self.assertEqual(float(rows[0]["input_fps"]), 10)
        self.assertEqual(float(rows[0]["output_fps"]), 10)
        self.assertEqual(rows[2]["output_path"], "")
        self.assertEqual((self.personal / "clean/synthetic_copy.avi").read_bytes(), self.digest)
        reader = VideoSource(video=self.personal / "clean/synthetic_trim.mp4")
        try:
            means = []
            while (item := reader.read()) is not None:
                means.append(float(item[2].mean()))
            self.assertEqual(len(means), 3)
            for actual, expected in zip(means, (40, 60, 80)):
                self.assertAlmostEqual(actual, expected, delta=5)
        finally:
            reader.release()
        self.assertEqual(self.raw.read_bytes(), self.digest)
        self.assertTrue(self.log.read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertEqual(rows[0]["operator"], "lilei")

    def test_preflight_rejects_invalid_batch_before_any_output(self):
        invalid = [self.job(clean_id="../escape"), self.job(start="nan"), self.job(start="0.5", end="0.2"),
                   self.job("copy"), self.job("unknown"), dict(self.job(), reason=""),
                   dict(self.job(), raw_id="missing")]
        for row in invalid:
            with self.subTest(row=row), self.assertRaises(ValueError):
                self.run_plan([self.job(clean_id="valid_first"), row])
            self.assertFalse(self.log.exists())
            self.assertFalse((self.personal / "clean").exists())
        with self.assertRaises(ValueError):
            self.run_plan([self.job(), self.job()])
        with self.assertRaises(ValueError):
            self.run_plan([self.job(clean_id="same"), self.job(clean_id="SAME")])

    def test_owner_path_and_duplicate_source_split_rejected(self):
        original = cleaning.read_csv(self.manifest, cleaning.MANIFEST_FIELDS)[0]
        for changes in ({"owner": "xuwenjie"}, {"path": "data/xuwenjie/raw/synthetic.avi"},
                        {"path": str(self.raw)}, {"split": "other"}):
            self.write(self.manifest, cleaning.MANIFEST_FIELDS, [dict(original, **changes)])
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.run_plan([self.job()])
        self.write(self.manifest, cleaning.MANIFEST_FIELDS,
                   [original, dict(original, raw_id="duplicate", split="tune")])
        with self.assertRaises(ValueError):
            self.run_plan([self.job()])
        self.assertEqual(self.raw.read_bytes(), self.digest)

    def test_log_append_and_no_overwrite(self):
        self.run_plan([self.job()])
        before = self.log.read_bytes()
        video = self.personal / "clean/synthetic_trim.mp4"
        digest = hashlib.sha256(video.read_bytes()).digest()
        with self.assertRaises(ValueError):
            self.run_plan([self.job()])
        self.assertEqual(self.log.read_bytes(), before)
        self.assertEqual(hashlib.sha256(video.read_bytes()).digest(), digest)
        self.run_plan([self.job("exclude", "next", "", "")])
        self.assertEqual(len(cleaning.read_csv(self.log, cleaning.LOG_FIELDS)), 2)
        with self.assertRaises(ValueError):
            cleaning.prepare("lilei", self.log, root=self.root)

    def test_existing_unlogged_output_is_not_overwritten(self):
        output = self.personal / "clean"
        output.mkdir()
        sentinel = output / "synthetic_trim.avi"
        sentinel.write_bytes(b"existing user data")
        with self.assertRaises(ValueError):
            self.run_plan([self.job()])
        self.assertEqual(sentinel.read_bytes(), b"existing user data")
        self.assertFalse(self.log.exists())

    def test_empty_and_out_of_duration_intervals_logged_failed(self):
        for start, end, name in (("0.21", "0.22", "empty"), ("0.5", "2", "too_long")):
            with self.subTest(name=name), self.assertRaises(VideoIOError):
                self.run_plan([self.job(clean_id=name, start=start, end=end)])
        rows = cleaning.read_csv(self.log, cleaning.LOG_FIELDS)
        self.assertEqual([r["status"] for r in rows], ["failed", "failed"])
        self.assertEqual([r["output_frames"] for r in rows], ["0", "5"])
        self.assertEqual(self.raw.read_bytes(), self.digest)

    def test_failed_verification_stops_batch_and_preserves_traceback(self):
        with patch("prepare_data.verify_video", side_effect=TypeError("injected programming error")):
            with self.assertRaisesRegex(TypeError, "injected"):
                self.run_plan([self.job(), self.job("exclude", "not_attempted", "", "")])
        rows = cleaning.read_csv(self.log, cleaning.LOG_FIELDS)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "failed")
        self.assertEqual(rows[0]["output_frames"], "3")
        self.assertEqual(self.raw.read_bytes(), self.digest)

    def test_cli_help_and_bad_header(self):
        import subprocess
        import sys
        result = subprocess.run([sys.executable, str(cleaning.ROOT / "prepare_data.py"), "--help"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--student", result.stdout)
        self.plan.write_text("raw_id,clean_id\nsynthetic,foo\n", encoding="utf-8-sig")
        with self.assertRaises(ValueError):
            cleaning.prepare("lilei", self.plan, root=self.root)

    def test_writer_failure_releases_source_and_records_failure(self):
        reader = VideoSource(video=self.raw)
        with patch("prepare_data.VideoSource", return_value=reader), \
                patch("prepare_data.open_writer", side_effect=VideoIOError("injected writer failure")):
            with self.assertRaisesRegex(VideoIOError, "writer failure"):
                self.run_plan([self.job()])
        self.assertFalse(reader.capture.isOpened())
        row = cleaning.read_csv(self.log, cleaning.LOG_FIELDS)[0]
        self.assertEqual(row["status"], "failed")
        self.assertEqual(row["output_frames"], "0")
        self.assertEqual(self.raw.read_bytes(), self.digest)


if __name__ == "__main__":
    unittest.main()
