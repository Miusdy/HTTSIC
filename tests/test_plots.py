"""Synthetic figures only; these are not course experiment results."""

import math
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

import plots


KCF_TRUE = ["LEFT", "RIGHT", "STILL"]
KCF_PRED = ["LEFT", "RIGHT", "STILL", "UNKNOWN", "LOST"]
MATRIX = [[10, 1, 2, 3, 0],
          [1, 20, 2, 4, 1],
          [2, 3, 15, 5, 2]]


class TemporaryDirectoryMixin:
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.root = Path(self._temp.name)
        self.addCleanup(self._temp.cleanup)


class ConfusionTests(TemporaryDirectoryMixin, unittest.TestCase):
    def test_writes_a_readable_png(self):
        target = self.root / "confusion.png"
        plots.save_confusion(MATRIX, KCF_TRUE, KCF_PRED, target)
        self.assertTrue(target.exists())
        self.assertGreater(target.stat().st_size, 500)
        image = cv2.imread(str(target))
        self.assertIsNotNone(image, "PNG should decode")

    def test_does_not_modify_the_input_matrix(self):
        matrix = [row[:] for row in MATRIX]
        snapshot = [row[:] for row in matrix]
        plots.save_confusion(matrix, KCF_TRUE, KCF_PRED, self.root / "c.png")
        self.assertEqual(matrix, snapshot)

    def test_drawn_values_are_the_supplied_counts(self):
        # Guards against silent normalisation: the figure must show raw counts.
        drawn = plots._as_matrix(MATRIX, 3, 5)
        np.testing.assert_array_equal(drawn, np.array(MATRIX, dtype=float))

    def test_creates_missing_directories(self):
        target = self.root / "nested" / "deeper" / "confusion.png"
        plots.save_confusion(MATRIX, KCF_TRUE, KCF_PRED, target)
        self.assertTrue(target.exists())

    def test_all_zero_matrix_is_accepted(self):
        zero = [[0] * 5 for _ in range(3)]
        target = self.root / "zero.png"
        plots.save_confusion(zero, KCF_TRUE, KCF_PRED, target)
        self.assertTrue(target.exists())

    def test_shape_mismatch_is_rejected(self):
        with self.assertRaises(ValueError):
            plots.save_confusion([[0] * 4 for _ in range(3)], KCF_TRUE, KCF_PRED,
                                 self.root / "bad.png")

    def test_negative_counts_are_rejected(self):
        bad = [[0] * 5 for _ in range(3)]
        bad[0][0] = -1
        with self.assertRaises(ValueError):
            plots.save_confusion(bad, KCF_TRUE, KCF_PRED, self.root / "neg.png")

    def test_non_finite_counts_are_rejected(self):
        bad = [[0] * 5 for _ in range(3)]
        bad[1][1] = math.nan
        with self.assertRaises(ValueError):
            plots.save_confusion(bad, KCF_TRUE, KCF_PRED, self.root / "nan.png")

    def test_empty_labels_are_rejected(self):
        with self.assertRaises(ValueError):
            plots.save_confusion([], [], [], self.root / "empty.png")

    def test_task_can_be_inferred(self):
        self.assertEqual(plots._guess_task(KCF_TRUE), "kcf")
        self.assertEqual(plots._guess_task(["APPROACH", "AWAY", "STILL"]), "csrt")
        self.assertIsNone(plots._guess_task(["A", "B"]))

    def test_explicit_task_overrides_inference(self):
        target = self.root / "explicit.png"
        plots.save_confusion(MATRIX, KCF_TRUE, KCF_PRED, target, task="csrt")
        self.assertTrue(target.exists())


class FeatureCurveTests(TemporaryDirectoryMixin, unittest.TestCase):
    def test_writes_a_readable_png(self):
        target = self.root / "curve.png"
        times = [i * 0.1 for i in range(30)]
        features = [0.01 * i - 0.15 for i in range(30)]
        plots.save_feature_curve(times, features, 0.02, target)
        self.assertTrue(target.exists())
        self.assertGreater(target.stat().st_size, 500)
        self.assertIsNotNone(cv2.imread(str(target)))

    def test_missing_features_are_tolerated(self):
        times = [0.0, 0.1, 0.2, 0.3]
        features = [0.01, None, math.nan, -0.02]
        target = self.root / "gaps.png"
        plots.save_feature_curve(times, features, 0.02, target)
        self.assertTrue(target.exists())

    def test_length_mismatch_is_rejected(self):
        with self.assertRaises(ValueError):
            plots.save_feature_curve([0.0, 0.1, 0.2], [0.1, 0.2], 0.02,
                                     self.root / "short.png")

    def test_all_missing_timestamps_are_rejected(self):
        with self.assertRaises(ValueError):
            plots.save_feature_curve([None, None], [0.1, 0.2], 0.02,
                                     self.root / "empty-time.png")

    def test_empty_input_is_rejected(self):
        with self.assertRaises(ValueError):
            plots.save_feature_curve([], [], 0.02, self.root / "empty.png")

    def test_threshold_pair_is_supported(self):
        target = self.root / "pair.png"
        plots.save_feature_curve([0.0, 0.5, 1.0], [0.05, 0.1, 0.15], (0.02, 0.08), target)
        self.assertTrue(target.exists())

    def test_negative_threshold_is_symmetrised(self):
        self.assertEqual(plots._threshold_pair(-0.02), (-0.02, 0.02))

    def test_reversed_pair_is_ordered(self):
        self.assertEqual(plots._threshold_pair((0.08, 0.02)), (0.02, 0.08))

    def test_non_numeric_threshold_is_rejected(self):
        for bad in ("wide", None, True):
            with self.subTest(threshold=bad):
                with self.assertRaises(ValueError):
                    plots.save_feature_curve([0.0, 1.0], [0.1, 0.2], bad,
                                             self.root / "bad.png")

    def test_three_entry_pair_is_rejected(self):
        with self.assertRaises(ValueError):
            plots.save_feature_curve([0.0, 1.0], [0.1, 0.2], (0.0, 0.1, 0.2),
                                     self.root / "triple.png")

    def test_task_appears_in_title(self):
        target = self.root / "task.png"
        plots.save_feature_curve([0.0, 1.0], [0.1, 0.2], 0.08, target, task="csrt")
        self.assertTrue(target.exists())

    def test_missing_features_become_nan_not_zero(self):
        # Zero would be a real feature value inside the threshold band; missing
        # observations must break the line instead of faking a STILL reading.
        series = plots._numeric_series([1.0, None, math.nan, 2.0], "features")
        self.assertTrue(math.isnan(series[1]))
        self.assertTrue(math.isnan(series[2]))
        self.assertEqual(series[0], 1.0)
        self.assertEqual(series[3], 2.0)


class FigureHygieneTests(TemporaryDirectoryMixin, unittest.TestCase):
    def test_figures_are_closed_after_saving(self):
        import matplotlib.pyplot as plt
        before = set(plt.get_fignums())
        plots.save_confusion(MATRIX, KCF_TRUE, KCF_PRED, self.root / "c.png")
        plots.save_feature_curve([0.0, 1.0], [0.1, 0.2], 0.02, self.root / "f.png")
        after = set(plt.get_fignums())
        self.assertEqual(after - before, set(), "figures should be closed")


if __name__ == "__main__":
    unittest.main()
