"""Synthetic canvas fixtures only; these are not hand-video experiment results."""

import math
import unittest

import numpy as np

import overlay


def make_frame(height=240, width=320):
    frame = np.zeros((height, width, 3), dtype=np.uint8)
    frame[:, :] = (40, 60, 80)
    return frame


class CopyContractTests(unittest.TestCase):
    """The tracker keeps reading the original frame, so it must stay untouched."""

    def test_returns_a_new_array(self):
        frame = make_frame()
        result = overlay.draw_overlay(frame, (10, 10, 50, 40), "RIGHT", {})
        self.assertIsNot(result, frame)

    def test_input_frame_is_not_modified(self):
        frame = make_frame()
        before = frame.copy()
        overlay.draw_overlay(frame, (10, 10, 50, 40), "RIGHT",
                             {"task": "kcf", "fps": 30.0, "processing_ms": 5.5})
        self.assertTrue(np.array_equal(before, frame))

    def test_shape_and_dtype_are_preserved(self):
        frame = make_frame()
        result = overlay.draw_overlay(frame, (10, 10, 50, 40), "STILL", {})
        self.assertEqual(result.shape, frame.shape)
        self.assertEqual(result.dtype, frame.dtype)

    def test_drawing_changes_pixels(self):
        frame = make_frame()
        result = overlay.draw_overlay(frame, (10, 10, 50, 40), "RIGHT", {})
        self.assertFalse(np.array_equal(result, frame))


class BoxHandlingTests(unittest.TestCase):
    def setUp(self):
        self.frame = make_frame()

    def test_none_box_still_draws_state(self):
        result = overlay.draw_overlay(self.frame, None, "LOST", {})
        self.assertFalse(np.array_equal(result, self.frame))

    def test_zero_area_box_is_skipped(self):
        base = overlay.draw_overlay(self.frame, None, "RIGHT", {})
        zero = overlay.draw_overlay(self.frame, (10, 10, 0, 0), "RIGHT", {})
        self.assertTrue(np.array_equal(base, zero))

    def test_out_of_bounds_box_is_clipped(self):
        for box in ((-50, -50, 30, 30), (310, 230, 100, 100), (0, 0, 9999, 9999)):
            with self.subTest(box=box):
                result = overlay.draw_overlay(self.frame, box, "RIGHT", {})
                self.assertEqual(result.shape, self.frame.shape)

    def test_nonfinite_box_is_skipped(self):
        for box in ((math.nan, 0, 10, 10), (0, math.inf, 10, 10)):
            with self.subTest(box=box):
                result = overlay.draw_overlay(self.frame, box, "RIGHT", {})
                self.assertEqual(result.shape, self.frame.shape)

    def test_malformed_box_is_skipped(self):
        for box in ((1, 2, 3), "abcd", 42):
            with self.subTest(box=box):
                result = overlay.draw_overlay(self.frame, box, "RIGHT", {})
                self.assertEqual(result.shape, self.frame.shape)


class StateRenderingTests(unittest.TestCase):
    def test_every_known_state_renders(self):
        frame = make_frame()
        for state in ("RIGHT", "LEFT", "APPROACH", "AWAY", "STILL", "UNKNOWN", "LOST"):
            with self.subTest(state=state):
                result = overlay.draw_overlay(frame, (20, 20, 60, 50), state, {})
                self.assertFalse(np.array_equal(result, frame))

    def test_unknown_label_falls_back_to_default_colour(self):
        self.assertEqual(overlay._state_color("WHATEVER"), overlay.DEFAULT_COLOR)

    def test_lowercase_state_is_accepted(self):
        frame = make_frame()
        result = overlay.draw_overlay(frame, (20, 20, 60, 50), "right", {})
        self.assertFalse(np.array_equal(result, frame))

    def test_empty_state_still_returns_copy(self):
        frame = make_frame()
        result = overlay.draw_overlay(frame, (20, 20, 60, 50), "", {})
        self.assertIsNot(result, frame)

    def test_lost_box_is_drawn_in_red(self):
        frame = make_frame()
        result = overlay.draw_overlay(frame, (50, 50, 40, 40), "LOST", {})
        top_edge = result[50, 55:85]
        self.assertTrue(np.any(top_edge[:, 2] > 150), "red channel should be strong")
        self.assertTrue(np.all(top_edge[:, 1] < 120), "green channel should stay low")

    def test_directional_box_is_drawn_in_green(self):
        frame = make_frame()
        result = overlay.draw_overlay(frame, (50, 50, 40, 40), "RIGHT", {})
        top_edge = result[50, 55:85]
        self.assertTrue(np.any(top_edge[:, 1] > 150), "green channel should be strong")
        self.assertTrue(np.all(top_edge[:, 2] < 120), "red channel should stay low")


class MetricsTests(unittest.TestCase):
    def test_fps_is_explicitly_labelled_as_algorithm_rate(self):
        lines = overlay._metric_lines('STILL', {'fps': 20, 'processing_ms': 50})
        self.assertIn('ALG FPS 20.0', ' '.join(lines))

    def setUp(self):
        self.frame = make_frame()

    def test_missing_metrics_defaults_to_none(self):
        result = overlay.draw_overlay(self.frame, (20, 20, 60, 50), "RIGHT")
        self.assertIsNot(result, self.frame)

    def test_empty_metrics_is_fine(self):
        result = overlay.draw_overlay(self.frame, (20, 20, 60, 50), "RIGHT", {})
        self.assertIsNot(result, self.frame)

    def test_full_metrics_are_rendered(self):
        metrics = {"task": "csrt", "fps": 29.97, "processing_ms": 12.34,
                   "frame_idx": 7, "feature": -0.0234}
        result = overlay.draw_overlay(self.frame, (20, 20, 60, 50), "APPROACH", metrics)
        self.assertFalse(np.array_equal(result, self.frame))

    def test_unusable_metric_values_are_ignored(self):
        metrics = {"task": None, "fps": "fast", "processing_ms": math.nan,
                   "frame_idx": -3, "feature": math.inf}
        result = overlay.draw_overlay(self.frame, (20, 20, 60, 50), "STILL", metrics)
        self.assertEqual(result.shape, self.frame.shape)

    def test_non_dict_metrics_is_ignored(self):
        result = overlay.draw_overlay(self.frame, (20, 20, 60, 50), "STILL", "nope")
        self.assertEqual(result.shape, self.frame.shape)


class RobustnessTests(unittest.TestCase):
    def test_small_canvas_does_not_raise(self):
        for shape in ((40, 60, 3), (90, 120, 3), (720, 1280, 3)):
            with self.subTest(shape=shape):
                frame = np.zeros(shape, dtype=np.uint8)
                result = overlay.draw_overlay(frame, (1, 1, 5, 5), "UNKNOWN",
                                              {"task": "kcf", "fps": 30.0})
                self.assertEqual(result.shape, shape)

    def test_non_array_frame_is_rejected(self):
        with self.assertRaises(TypeError):
            overlay.draw_overlay(None, (10, 10, 5, 5), "RIGHT", {})

    def test_single_channel_frame_is_rejected(self):
        gray = np.zeros((100, 100), dtype=np.uint8)
        with self.assertRaises(ValueError):
            overlay.draw_overlay(gray, (10, 10, 5, 5), "RIGHT", {})


if __name__ == "__main__":
    unittest.main()
