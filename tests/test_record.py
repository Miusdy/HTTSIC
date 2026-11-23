"""Synthetic frames only; no camera is opened by these tests."""

import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

import record
from prepare_data import MANIFEST_FIELDS


class FakeCapture:
    """Stand-in for cv2.VideoCapture that yields a fixed number of frames."""

    def __init__(self, frames, size=(record.HEIGHT, record.WIDTH, 3)):
        self._frames = [np.zeros(size, dtype=np.uint8) for _ in range(frames)]
        self.released = False

    def read(self):
        if self._frames:
            return True, self._frames.pop(0)
        return False, None

    def release(self):
        self.released = True

    def set(self, prop, value):
        return True


class StepClock:
    """Monotonic clock that advances by a fixed step on every call."""

    def __init__(self, step=0.05):
        self.now = 0.0
        self.step = step

    def __call__(self):
        value = self.now
        self.now += self.step
        return value


class ArgumentTests(unittest.TestCase):
    def base(self, **overrides):
        argv = ["--student", "lilei", "--camera", "0", "--raw-id", "LL_simple_01",
                "--condition", "simple", "--split", "tune", "--seconds", "25"]
        return argv

    def test_valid_arguments_parse(self):
        args = record.parse_args(self.base())
        self.assertEqual(args.student, "lilei")
        self.assertEqual(args.camera, 0)
        self.assertEqual(args.raw_id, "LL_simple_01")
        self.assertEqual(args.condition, "simple")
        self.assertEqual(args.split, "tune")
        self.assertEqual(args.seconds, 25.0)
        self.assertFalse(args.no_preview)

    def test_missing_required_argument_exits(self):
        with self.assertRaises(SystemExit):
            record.parse_args(["--student", "lilei"])

    def test_bad_condition_exits(self):
        argv = self.base()
        argv[argv.index("--condition") + 1] = "sunny"
        with self.assertRaises(SystemExit):
            record.parse_args(argv)

    def test_bad_split_exits(self):
        argv = self.base()
        argv[argv.index("--split") + 1] = "validation"
        with self.assertRaises(SystemExit):
            record.parse_args(argv)

    def test_bad_backend_exits(self):
        with self.assertRaises(SystemExit):
            record.parse_args(self.base() + ["--backend", "v4l2"])


class PathTests(unittest.TestCase):
    def test_target_path_layout(self):
        path = record.target_path(Path("R"), "xuwenjie", "XW_clutter_03")
        self.assertEqual(path.as_posix(), "R/data/xuwenjie/raw/XW_clutter_03.avi")


class CaptureLoopTests(unittest.TestCase):
    def test_stops_after_the_time_budget(self):
        capture = FakeCapture(100)
        writer = Mock()
        frames, elapsed = record.capture_loop(capture, writer, 0.15, preview=False,
                                              clock=StepClock(0.05))
        self.assertEqual(frames, 3)
        self.assertEqual(writer.write.call_count, 3)
        self.assertAlmostEqual(elapsed, 0.2)

    def test_camera_read_failure_is_not_a_normal_stop(self):
        capture = FakeCapture(4)
        writer = Mock()
        with self.assertRaisesRegex(record.CaptureError, "frame 4") as raised:
            record.capture_loop(capture, writer, 10.0, preview=False,
                                clock=StepClock(0.01))
        self.assertEqual(raised.exception.frames, 4)
        self.assertEqual(writer.write.call_count, 4)

    def test_preview_draws_on_a_copy_only(self):
        capture = FakeCapture(2)
        writer = Mock()
        seen = []

        def fake_imshow(_name, image):
            seen.append(image.copy())

        with patch.object(record.cv2, "imshow", side_effect=fake_imshow), \
                patch.object(record.cv2, "waitKey", return_value=255), \
                patch.object(record.cv2, "getWindowProperty", return_value=1):
            record.capture_loop(capture, writer, 0.01, preview=True,
                                clock=StepClock(0.05))

        written = [call.args[0] for call in writer.write.call_args_list]
        self.assertTrue(written)
        for frame in written:
            # The fake frames start all-zero; any drawn overlay would break this.
            self.assertTrue(np.array_equal(frame, np.zeros_like(frame)),
                            "written frame must stay unmodified")

    def test_quit_key_stops_early(self):
        capture = FakeCapture(50)
        writer = Mock()
        with patch.object(record.cv2, "imshow"), \
                patch.object(record.cv2, "waitKey", return_value=ord("q")), \
                patch.object(record.cv2, "getWindowProperty", return_value=1):
            frames, _ = record.capture_loop(capture, writer, 10.0, preview=True,
                                            clock=StepClock(0.01))
        self.assertEqual(frames, 1)


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.root = Path(self._temp.name)
        self.addCleanup(self._temp.cleanup)

    def row(self, raw_id="LL_simple_01"):
        return {"raw_id": raw_id, "owner": "lilei", "path": "data/lilei/raw/x.avi",
                "condition": "simple", "split": "tune"}

    def read_rows(self, path):
        with path.open(encoding="utf-8-sig", newline="") as stream:
            return list(csv.DictReader(stream))

    def test_header_written_once(self):
        manifest = self.root / "manifest.csv"
        record.append_manifest(manifest, self.row("A1"))
        record.append_manifest(manifest, self.row("B2"))
        with manifest.open(encoding="utf-8-sig", newline="") as stream:
            header = stream.readline().strip().split(",")
        self.assertEqual(header, MANIFEST_FIELDS)
        rows = self.read_rows(manifest)
        self.assertEqual([row["raw_id"] for row in rows], ["A1", "B2"])

    def test_only_one_bom_at_file_start(self):
        manifest = self.root / "manifest.csv"
        record.append_manifest(manifest, self.row("A1"))
        record.append_manifest(manifest, self.row("B2"))
        data = manifest.read_bytes()
        self.assertTrue(data.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(data.count(b"\xef\xbb\xbf"), 1, "BOM must not repeat mid-file")

    def test_missing_fields_become_empty(self):
        manifest = self.root / "manifest.csv"
        record.append_manifest(manifest, {"raw_id": "A1"})
        row = self.read_rows(manifest)[0]
        self.assertEqual(row["condition"], "")
        self.assertEqual(set(row.keys()), set(MANIFEST_FIELDS))


class RecordTests(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.root = Path(self._temp.name)
        self.addCleanup(self._temp.cleanup)

    def make_args(self, **overrides):
        base = dict(student="lilei", camera=0, raw_id="LL_simple_01",
                    condition="simple", split="tune", seconds=5.0,
                    backend="auto", notes="", no_preview=True, root=self.root)
        base.update(overrides)
        return type("Args", (), base)()

    def test_refuses_to_overwrite(self):
        target = record.target_path(self.root, "lilei", "LL_simple_01")
        target.parent.mkdir(parents=True)
        target.write_bytes(b"existing")
        with self.assertRaises(SystemExit):
            record.record(self.make_args())

    def test_rejects_nonpositive_seconds(self):
        for seconds in (0, -1, float('nan'), float('inf')):
            with self.subTest(seconds=seconds), self.assertRaises(SystemExit):
                record.record(self.make_args(seconds=seconds))

    def test_rejects_unsafe_raw_id(self):
        with self.assertRaises(ValueError):
            record.record(self.make_args(raw_id="../escape"))

    def test_end_to_end_writes_video_and_manifest(self):
        capture = FakeCapture(6)
        with patch.object(record.video_io, "open_camera", return_value=capture), \
                patch('time.monotonic', side_effect=StepClock(1.0)), \
                patch.object(capture, 'set', wraps=capture.set) as setting:
            row = record.record(self.make_args(seconds=6))
        setting.assert_called_once_with(record.cv2.CAP_PROP_FPS, record.REQUESTED_FPS)

        target = record.target_path(self.root, "lilei", "LL_simple_01")
        self.assertTrue(target.exists(), "video should be written")
        self.assertEqual(row["frame_count"], 6)
        self.assertEqual(row["width"], record.WIDTH)
        self.assertEqual(row["height"], record.HEIGHT)
        self.assertTrue(row["path"].startswith("data/lilei/raw/"))
        self.assertFalse(Path(row["path"]).is_absolute())

        manifest = self.root / "data" / "lilei" / "manifest.csv"
        with manifest.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["raw_id"], "LL_simple_01")
        self.assertEqual(rows[0]["owner"], "lilei")
        self.assertEqual(rows[0]["condition"], "simple")
        self.assertEqual(rows[0]["split"], "tune")
        self.assertTrue(capture.released, "camera must be released")

    def test_no_frames_removes_partial_file(self):
        capture = FakeCapture(0)
        with patch.object(record.video_io, "open_camera", return_value=capture):
            with self.assertRaisesRegex(record.CaptureError, 'frame 0'):
                record.record(self.make_args())
        target = record.target_path(self.root, "lilei", "LL_simple_01")
        self.assertFalse(target.exists(), "empty recording must not be left behind")
        self.assertTrue(capture.released)
        self.assertFalse((self.root / 'data/lilei/manifest.csv').exists())

    def test_disconnect_preserves_partial_without_appending_manifest(self):
        capture = FakeCapture(2)
        manifest = self.root / 'data/lilei/manifest.csv'
        record.append_manifest(manifest, {'raw_id': 'existing'})
        before = manifest.read_bytes()
        with patch.object(record.video_io, 'open_camera', return_value=capture), \
                patch('time.monotonic', side_effect=StepClock(0.1)):
            with self.assertRaisesRegex(record.CaptureError, 'frame 2'):
                record.record(self.make_args())
        self.assertTrue(capture.released)
        self.assertEqual(manifest.read_bytes(), before)
        target = record.target_path(self.root, 'lilei', 'LL_simple_01')
        self.assertEqual(record.video_io.verify_video(
            target, 2, (record.WIDTH, record.HEIGHT), record.REQUESTED_FPS), 2)

    def test_wrong_camera_dimensions_fail_before_writing(self):
        capture = FakeCapture(1, (720, 1280, 3))
        with patch.object(record.video_io, 'open_camera', return_value=capture):
            with self.assertRaisesRegex(record.CaptureError, 'shape'):
                record.record(self.make_args())
        self.assertTrue(capture.released)
        self.assertFalse(record.target_path(self.root, 'lilei', 'LL_simple_01').exists())
        self.assertFalse((self.root / 'data/lilei/manifest.csv').exists())

    def test_user_quit_still_records_a_valid_short_session(self):
        capture = FakeCapture(2)
        with patch.object(record.video_io, 'open_camera', return_value=capture), \
                patch.object(record.cv2, 'imshow'), \
                patch.object(record.cv2, 'waitKey', return_value=ord('q')), \
                patch.object(record.cv2, 'getWindowProperty', return_value=1), \
                patch.object(record.cv2, 'destroyAllWindows'):
            row = record.record(self.make_args(no_preview=False))
        self.assertEqual(row['frame_count'], 1)
        self.assertTrue(capture.released)
        self.assertTrue((self.root / 'data/lilei/manifest.csv').exists())


class RateNoteTests(unittest.TestCase):
    def test_on_target_rate_keeps_notes(self):
        self.assertEqual(record._rate_note(30.0, 5.0, "ok"), "ok")

    def test_slow_capture_is_flagged(self):
        note = record._rate_note(12.0, 5.0, "")
        self.assertIn("time distortion", note)

    def test_short_session_is_not_judged(self):
        self.assertEqual(record._rate_note(5.0, 0.2, ""), "")

    def test_existing_notes_are_preserved(self):
        note = record._rate_note(10.0, 5.0, "hand too close")
        self.assertTrue(note.startswith("hand too close;"))


if __name__ == "__main__":
    unittest.main()
