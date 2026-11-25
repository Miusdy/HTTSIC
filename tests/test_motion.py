"""Synthetic numeric fixtures only; these are not hand-video experiment results."""

from contextlib import redirect_stderr
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import main
from motion import MotionJudge


def config(task="kcf", **changes):
    values = main.load_config(task)
    values.update(window_s=0.25, ema_alpha=1.0, confirm_s=0.0)
    values.update(changes)
    return values


def center_box(center, frame_width=200):
    return (center * frame_width - 10, 10, 20, 20)


def area_box(area):
    return (10, 10, area, 1)


class MotionTests(unittest.TestCase):
    def test_first_frame_and_insufficient_window_are_unknown(self):
        for task, box in (("kcf", center_box(0.5)), ("csrt", area_box(100))):
            with self.subTest(task=task):
                judge = MotionJudge(task, config(task))
                for timestamp in (0, 0.1, 0.249):
                    self.assertEqual(judge.update(box, timestamp, 200),
                                     {"state": "UNKNOWN", "feature": None, "ready": False})
                self.assertEqual(judge.update(box, 0.25, 200),
                                 {"state": "STILL", "feature": 0.0, "ready": True})
        judge = MotionJudge("kcf", config(window_s=1e-13))
        self.assertEqual(judge.update(center_box(0.5), 0, 200)["state"], "UNKNOWN")

    def test_kcf_directions_and_strict_threshold_boundaries(self):
        for delta, state in ((0.25, "RIGHT"), (-0.25, "LEFT"), (0, "STILL"),
                             (0.125, "STILL"), (-0.125, "STILL"), (0.0625, "STILL")):
            with self.subTest(delta=delta):
                judge = MotionJudge("kcf", config(dx_threshold=0.125))
                judge.update(center_box(0.5), 0, 200)
                result = judge.update(center_box(0.5 + delta), 0.25, 200)
                self.assertEqual(result, {"state": state, "feature": delta, "ready": True})

    def test_kcf_uses_normalized_center_including_width(self):
        for frame_width in (200, 800):
            judge = MotionJudge("kcf", config())
            judge.update(center_box(0.25, frame_width), 0, frame_width)
            result = judge.update(center_box(0.5, frame_width), 0.25, frame_width)
            self.assertEqual(result["feature"], 0.25)
        judge = MotionJudge("kcf", config())
        judge.update((20, 0, 20, 20), 0, 200)
        self.assertAlmostEqual(judge.update((20, 0, 40, 20), 0.25, 200)["feature"], 0.05)

    def test_default_decimal_thresholds_do_not_turn_roundoff_into_motion(self):
        for task, box, start, threshold, positive, negative in (
                ("kcf", center_box, 0.5, 0.02, "RIGHT", "LEFT"),
                ("csrt", area_box, 100, 0.05, "APPROACH", "AWAY")):
            for sign in (-1, 1):
                for offset in (-1e-8, 0, 1e-8):
                    with self.subTest(task=task, sign=sign, offset=offset):
                        delta = sign * (threshold + offset)
                        changed = start + delta if task == "kcf" else start * (1 + delta)
                        judge = MotionJudge(task, config(task))
                        judge.update(box(start), 0, 200)
                        expected = (positive if sign > 0 else negative) if offset > 0 else "STILL"
                        result = judge.update(box(changed), 0.25, 200)
                        self.assertEqual(result["state"], expected)
                        self.assertAlmostEqual(result["feature"], delta)

    def test_csrt_directions_and_strict_threshold_boundaries(self):
        for area, state in ((150, "APPROACH"), (50, "AWAY"), (100, "STILL"),
                            (125, "STILL"), (75, "STILL"), (110, "STILL")):
            with self.subTest(area=area):
                judge = MotionJudge("csrt", config(area_ratio_threshold=0.25))
                judge.update(area_box(100), 0, 200)
                result = judge.update(area_box(area), 0.25, 200)
                self.assertEqual(result["state"], state)
                self.assertAlmostEqual(result["feature"], area / 100 - 1)
        judge = MotionJudge("csrt", config())
        judge.update((0, 0, 10, 20), 0, 200)
        self.assertEqual(judge.update((100, 50, 20, 10), 0.25, 200)["feature"], 0)

    def test_ema_smooths_observations_before_feature_calculation(self):
        cases = (("kcf", center_box, 0.25, 0.75, 0.25, 0.125),
                 ("csrt", area_box, 100, 200, 0.5, 175 / 150 - 1))
        for task, box, initial, changed, first, second in cases:
            with self.subTest(task=task):
                judge = MotionJudge(task, config(ema_alpha=0.5))
                judge.update(box(initial), 0, 200)
                self.assertAlmostEqual(judge.update(box(changed), 0.25, 200)["feature"], first)
                self.assertAlmostEqual(judge.update(box(changed), 0.5, 200)["feature"], second)

    def test_irregular_timestamps_choose_latest_reference_not_after_cutoff(self):
        judge = MotionJudge("kcf", config(window_s=0.3))
        for timestamp, center in ((0, 0.1), (0.11, 0.2), (0.29, 0.4)):
            judge.update(center_box(center), timestamp, 200)
        # At .4 the cutoff is .1, so the .11 sample is too new.
        self.assertAlmostEqual(judge.update(center_box(0.5), 0.4, 200)["feature"], 0.4)
        self.assertAlmostEqual(judge.update(center_box(0.6), 0.41, 200)["feature"], 0.4)
        self.assertAlmostEqual(judge.update(center_box(0.7), 0.6, 200)["feature"], 0.3)

    def test_csrt_sliding_reference_returns_to_still_after_growth_stops(self):
        judge = MotionJudge("csrt", config())
        states = [judge.update(area_box(area), index / 4, 200)["state"]
                  for index, area in enumerate((100, 150, 200, 200, 200))]
        self.assertEqual(states, ["UNKNOWN", "APPROACH", "APPROACH", "STILL", "STILL"])

    def test_confirmation_rejects_short_reversal_and_confirms_stop(self):
        judge = MotionJudge("kcf", config(window_s=0.1, confirm_s=0.1))
        samples = ((0, 0.2, "UNKNOWN"), (0.1, 0.3, "STILL"), (0.15, 0.35, "STILL"),
                   (0.2, 0.4, "RIGHT"), (0.25, 0.3, "RIGHT"), (0.3, 0.6, "RIGHT"),
                   (0.35, 0.2, "RIGHT"), (0.4, 0.1, "RIGHT"), (0.45, 0.1, "LEFT"),
                   (0.55, 0.1, "LEFT"), (0.65, 0.1, "STILL"))
        for timestamp, center, state in samples:
            with self.subTest(timestamp=timestamp):
                self.assertEqual(judge.update(center_box(center), timestamp, 200)["state"], state)

    def test_zero_confirmation_switches_on_first_ready_frame(self):
        judge = MotionJudge("csrt", config())
        judge.update(area_box(100), 0, 200)
        self.assertEqual(judge.update(area_box(200), 0.25, 200)["state"], "APPROACH")
        self.assertEqual(judge.update(area_box(50), 0.5, 200)["state"], "AWAY")

    def test_reset_clears_ema_window_candidate_and_confirmed_state(self):
        for task, box, start, changed in (("kcf", center_box, 0.2, 0.8),
                                           ("csrt", area_box, 100, 400)):
            with self.subTest(task=task):
                judge = MotionJudge(task, config(ema_alpha=0.5, confirm_s=0.1))
                judge.update(box(start), 0, 200)
                judge.update(box(changed), 0.25, 200)
                self.assertNotEqual(judge.update(box(changed), 0.35, 200)["state"], "STILL")
                judge.reset()
                # A new sequence may restart its clock; old EMA/direction must not leak.
                self.assertEqual(judge.update(box(start), 0, 200)["state"], "UNKNOWN")
                self.assertEqual(judge.update(box(start), 0.25, 200),
                                 {"state": "STILL", "feature": 0.0, "ready": True})
                self.assertEqual(judge.update(box(start), 0.35, 200)["state"], "STILL")
                judge.reset()
                judge.update(box(start), 0, 200)
                judge.update(box(changed), 0.25, 200)  # An unconfirmed candidate.
                judge.reset()
                judge.update(box(start), 1, 200)
                self.assertEqual(judge.update(box(changed), 1.25, 200)["state"], "STILL")

    def test_invalid_observation_is_lost_and_recovery_rewarms(self):
        bad_boxes = (None, (), (0, 0, 0, 20), (0, 0, 20, -1),
                     (float("nan"), 0, 20, 20), (0, 0, float("inf"), 20))
        for task, box, start, changed in (("kcf", center_box, 0.2, 0.8),
                                           ("csrt", area_box, 100, 400)):
            for bad in bad_boxes:
                with self.subTest(task=task, bad=bad):
                    judge = MotionJudge(task, config(task))
                    judge.update(box(start), 0, 200)
                    self.assertNotEqual(judge.update(box(changed), 0.25, 200)["state"], "STILL")
                    self.assertEqual(judge.update(bad, 0.5, 200),
                                     {"state": "LOST", "feature": None, "ready": False})
                    self.assertEqual(judge.update(box(start), 0.75, 200)["state"], "UNKNOWN")
                    self.assertEqual(judge.update(box(start), 1, 200)["state"], "STILL")

    def test_history_is_pruned_and_long_gap_uses_last_available_sample(self):
        judge = MotionJudge("kcf", config(window_s=0.3))
        for index in range(1000):
            judge.update(center_box(0.5), index / 10, 200)
        self.assertLessEqual(len(judge._history), 5)
        self.assertAlmostEqual(judge.update(center_box(0.6), 110, 200)["feature"], 0.1)
        self.assertEqual(len(judge._history), 2)

    def test_bad_clock_and_frame_width_fail_without_changing_history(self):
        judge = MotionJudge("kcf", config())
        judge.update(center_box(0.5), 1, 200)
        for timestamp, width in ((0.5, 200), (-1, 200), (float("nan"), 200),
                                 (float("inf"), 200), (True, 200), (1.25, 0),
                                 (1.25, -1), (1.25, float("nan")), (1.25, True)):
            with self.subTest(timestamp=timestamp, width=width), self.assertRaises(ValueError):
                judge.update(center_box(0.6), timestamp, width)
        self.assertEqual(judge.update(center_box(0.5), 1.25, 200)["feature"], 0)


class ConfigTests(unittest.TestCase):
    def test_default_configs_and_explicit_file_path(self):
        for task in ("kcf", "csrt"):
            values = main.load_config(task)
            MotionJudge(task, values)
            self.assertEqual(values["eval_warmup_s"], 0.4)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config with spaces.json"
            values = config(video_codec="MJPG", video_extension=".avi")
            path.write_text(json.dumps(values), encoding="utf-8")
            self.assertEqual(main.load_config("csrt", path), values)

    def test_missing_extra_and_non_object_configuration_are_rejected(self):
        values = config()
        missing = values.copy()
        del missing["confirm_s"]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.json"
            for document in ([], None, missing, dict(values, confirm_ms=100)):
                with self.subTest(document=document), self.assertRaises(ValueError):
                    path.write_text(json.dumps(document), encoding="utf-8")
                    main.load_config("kcf", path)
            path.write_text("{", encoding="utf-8")
            with self.assertRaises(json.JSONDecodeError):
                main.load_config("kcf", path)

    def test_invalid_field_types_and_ranges_are_rejected(self):
        cases = {
            "resize_width": (True, 0, 641, 640.0), "mirror": (True, 0, "false"),
            "window_s": (0, -1, "0.3", True, float("nan"), float("inf")),
            "ema_alpha": (0, -0.1, 1.01, False, float("nan")),
            "confirm_s": (-0.1, "0", True, float("inf")),
            "eval_warmup_s": (0, 0.1, False, float("nan")),
            "dx_threshold": (0, -0.01, True, float("inf")),
            "area_ratio_threshold": (0, -0.1, "0.08", float("nan")),
            "slider_speed": (0, -1, True, float("inf")),
            "radius_speed": (0, -1, "35", float("nan")),
            "video_codec": ("XVID", "MJPG", None), "video_extension": (".avi", "mp4", None),
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.json"
            for key, bad_values in cases.items():
                for value in bad_values:
                    with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                        path.write_text(json.dumps(config(**{key: value})), encoding="utf-8")
                        main.load_config("kcf", path)

    def test_warmup_covers_window_plus_confirmation_and_config_is_not_mutated(self):
        values = config(window_s=0.3, confirm_s=0.1, eval_warmup_s=0.4)
        before = values.copy()
        judge = MotionJudge("kcf", values)
        self.assertEqual(values, before)
        values["ema_alpha"] = 0.01
        self.assertEqual(judge.ema_alpha, 1.0)
        for changes in (dict(window_s=0.4, confirm_s=0.1), dict(window_s=0.5)):
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "eval_warmup_s"):
                MotionJudge("kcf", config(**changes))
        for task in ("KCF", "unknown", "../kcf"):
            with self.subTest(task=task):
                with self.assertRaisesRegex(ValueError, "Unknown task"):
                    main.load_config(task)
                with self.assertRaisesRegex(ValueError, "Unknown task"):
                    MotionJudge(task, config())

    def test_bad_config_cli_fails_before_opening_input_or_creating_output(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.json"
            output = Path(directory) / "output"
            path.write_text(json.dumps(config(ema_alpha=0)), encoding="utf-8")
            errors = io.StringIO()
            with patch("main.VideoSource") as source, redirect_stderr(errors):
                code = main.main(["--task", "kcf", "--student", "lilei", "--video", "unused.avi",
                                  "--config", str(path), "--out", str(output)])
            self.assertEqual(code, 1)
            self.assertIn("ema_alpha", errors.getvalue())
            source.assert_not_called()
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
