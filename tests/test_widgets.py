"""Synthetic numeric fixtures only; these are not hand-video experiment results."""

import math
import unittest

import numpy as np

import widgets


KCF_CONFIG = {"slider_speed": 0.4, "radius_speed": 35.0}
CSRT_CONFIG = {"slider_speed": 0.4, "radius_speed": 35.0}


class InitialValueTests(unittest.TestCase):
    def test_slider_starts_centred(self):
        self.assertEqual(widgets.initial_control("kcf"), widgets.SLIDER_INITIAL)

    def test_circle_starts_at_45(self):
        self.assertEqual(widgets.initial_control("csrt"), widgets.RADIUS_INITIAL)

    def test_unknown_task_is_rejected(self):
        with self.assertRaises(ValueError):
            widgets.initial_control("optical-flow")


class SliderMovementTests(unittest.TestCase):
    def test_right_moves_by_speed_times_dt(self):
        value = widgets.update_control("kcf", "RIGHT", 0.5, 0.5, KCF_CONFIG)
        self.assertAlmostEqual(value, 0.5 + 0.4 * 0.5)

    def test_left_moves_by_speed_times_dt(self):
        value = widgets.update_control("kcf", "LEFT", 0.5, 0.5, KCF_CONFIG)
        self.assertAlmostEqual(value, 0.5 - 0.4 * 0.5)

    def test_still_freezes(self):
        self.assertEqual(widgets.update_control("kcf", "STILL", 1.0, 0.3, KCF_CONFIG), 0.3)

    def test_unknown_freezes(self):
        self.assertEqual(widgets.update_control("kcf", "UNKNOWN", 1.0, 0.3, KCF_CONFIG), 0.3)

    def test_lost_freezes(self):
        self.assertEqual(widgets.update_control("kcf", "LOST", 1.0, 0.3, KCF_CONFIG), 0.3)

    def test_label_from_the_other_task_freezes(self):
        # APPROACH belongs to CSRT; feeding it to the slider must not move it.
        self.assertEqual(widgets.update_control("kcf", "APPROACH", 1.0, 0.4, KCF_CONFIG), 0.4)

    def test_upper_bound_is_respected(self):
        value = 0.5
        for _ in range(200):
            value = widgets.update_control("kcf", "RIGHT", 0.1, value, KCF_CONFIG)
        self.assertEqual(value, widgets.SLIDER_MAX)

    def test_lower_bound_is_respected(self):
        value = 0.5
        for _ in range(200):
            value = widgets.update_control("kcf", "LEFT", 0.1, value, KCF_CONFIG)
        self.assertEqual(value, widgets.SLIDER_MIN)


class CircleMovementTests(unittest.TestCase):
    def test_approach_grows_radius(self):
        value = widgets.update_control("csrt", "APPROACH", 0.2, 45.0, CSRT_CONFIG)
        self.assertAlmostEqual(value, 45.0 + 35.0 * 0.2)

    def test_away_shrinks_radius(self):
        value = widgets.update_control("csrt", "AWAY", 0.2, 45.0, CSRT_CONFIG)
        self.assertAlmostEqual(value, 45.0 - 35.0 * 0.2)

    def test_frozen_states_keep_radius(self):
        for state in ("STILL", "UNKNOWN", "LOST"):
            with self.subTest(state=state):
                self.assertEqual(
                    widgets.update_control("csrt", state, 1.0, 60.0, CSRT_CONFIG), 60.0)

    def test_label_from_the_other_task_freezes(self):
        self.assertEqual(widgets.update_control("csrt", "RIGHT", 1.0, 60.0, CSRT_CONFIG), 60.0)

    def test_radius_bounds_are_respected(self):
        high = 45.0
        for _ in range(200):
            high = widgets.update_control("csrt", "APPROACH", 0.1, high, CSRT_CONFIG)
        self.assertEqual(high, widgets.RADIUS_MAX)

        low = 45.0
        for _ in range(200):
            low = widgets.update_control("csrt", "AWAY", 0.1, low, CSRT_CONFIG)
        self.assertEqual(low, widgets.RADIUS_MIN)


class TimeStepTests(unittest.TestCase):
    def test_zero_dt_does_not_move(self):
        self.assertEqual(widgets.update_control("kcf", "RIGHT", 0.0, 0.5, KCF_CONFIG), 0.5)

    def test_negative_dt_is_treated_as_pause(self):
        self.assertEqual(widgets.update_control("kcf", "RIGHT", -1.0, 0.5, KCF_CONFIG), 0.5)

    def test_nonfinite_dt_is_treated_as_pause(self):
        for dt in (math.nan, math.inf, -math.inf):
            with self.subTest(dt=dt):
                self.assertEqual(widgets.update_control("kcf", "RIGHT", dt, 0.5, KCF_CONFIG), 0.5)


class ConfigValidationTests(unittest.TestCase):
    def test_missing_speed_key_is_reported(self):
        with self.assertRaises(ValueError):
            widgets.update_control("kcf", "RIGHT", 0.1, 0.5, {})

    def test_non_numeric_speed_is_rejected(self):
        with self.assertRaises(ValueError):
            widgets.update_control("kcf", "RIGHT", 0.1, 0.5, {"slider_speed": "fast"})

    def test_negative_speed_is_rejected(self):
        with self.assertRaises(ValueError):
            widgets.update_control("kcf", "RIGHT", 0.1, 0.5, {"slider_speed": -0.4})

    def test_boolean_speed_is_rejected(self):
        with self.assertRaises(ValueError):
            widgets.update_control("csrt", "APPROACH", 0.1, 45.0, {"radius_speed": True})


class ValueSanitisingTests(unittest.TestCase):
    def test_nonfinite_value_falls_back_to_initial(self):
        for bad in (math.nan, math.inf):
            with self.subTest(value=bad):
                self.assertEqual(
                    widgets.update_control("csrt", "STILL", 1.0, bad, CSRT_CONFIG),
                    widgets.RADIUS_INITIAL)

    def test_out_of_range_value_is_clamped_before_moving(self):
        value = widgets.update_control("kcf", "STILL", 1.0, 9.0, KCF_CONFIG)
        self.assertEqual(value, widgets.SLIDER_MAX)


class DrawingTests(unittest.TestCase):
    def setUp(self):
        self.canvas = np.zeros((240, 320, 3), dtype=np.uint8)

    def test_draw_returns_none_and_paints(self):
        before = self.canvas.copy()
        self.assertIsNone(widgets.draw_control(self.canvas, "kcf", 0.5))
        self.assertFalse(np.array_equal(before, self.canvas))

    def test_draw_circle_paints(self):
        before = self.canvas.copy()
        self.assertIsNone(widgets.draw_control(self.canvas, "csrt", 45.0))
        self.assertFalse(np.array_equal(before, self.canvas))

    def test_boundary_values_do_not_raise(self):
        for value in (0.0, 1.0, -5.0, 5.0):
            with self.subTest(task="kcf", value=value):
                widgets.draw_control(self.canvas, "kcf", value)
        for value in (20.0, 90.0, -100.0, 1000.0):
            with self.subTest(task="csrt", value=value):
                widgets.draw_control(self.canvas, "csrt", value)

    def test_small_canvas_does_not_raise(self):
        for shape in ((40, 60, 3), (120, 80, 3), (480, 640, 3)):
            with self.subTest(shape=shape):
                canvas = np.zeros(shape, dtype=np.uint8)
                widgets.draw_control(canvas, "kcf", 0.7)
                widgets.draw_control(canvas, "csrt", 60.0)

    def test_unknown_task_is_rejected(self):
        with self.assertRaises(ValueError):
            widgets.draw_control(self.canvas, "optical-flow", 0.5)

    def test_nonfinite_value_does_not_raise(self):
        widgets.draw_control(self.canvas, "kcf", math.nan)
        widgets.draw_control(self.canvas, "csrt", math.inf)


if __name__ == "__main__":
    unittest.main()
