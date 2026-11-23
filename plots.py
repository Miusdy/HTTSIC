"""Save the evaluation figures: confusion matrix and feature curve.

This module only draws what it is handed (roadmap 3.1). It never recomputes a
denominator, rescales counts or drops rows, and it never mutates the arrays it
receives.

Figure text stays in English on purpose: matplotlib's default font carries no
CJK glyphs, so Chinese labels would render as empty boxes.

``save_confusion`` expects the shape ``evaluate.py`` produces: a 3 x 5 integer
matrix with three ground-truth rows and five prediction columns (the task's
three actions plus UNKNOWN and LOST).
"""

from __future__ import annotations

import math
from numbers import Real
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

DEFAULT_DPI = 150
_MATRIX_CMAP = "Blues"
_CURVE_COLOR = "#1f77b4"
_THRESHOLD_COLOR = "#d62728"
_ZERO_COLOR = "#7f7f7f"


def _guess_task(labels) -> str | None:
    """Infer the task name from its action labels, when they are recognisable."""
    names = {str(item).upper() for item in labels}
    if "LEFT" in names or "RIGHT" in names:
        return "kcf"
    if "APPROACH" in names or "AWAY" in names:
        return "csrt"
    return None


def _prepare_path(output_path) -> Path:
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    return target


def _as_matrix(matrix, rows: int, columns: int) -> np.ndarray:
    """Validate the matrix shape without altering the caller's data."""
    array = np.asarray(matrix)
    if array.ndim != 2:
        raise ValueError("matrix must be two dimensional")
    if array.shape != (rows, columns):
        raise ValueError(
            f"matrix shape {array.shape} does not match labels ({rows}, {columns})")
    if not np.issubdtype(array.dtype, np.number):
        raise ValueError("matrix must contain numbers")
    if not np.all(np.isfinite(array)):
        raise ValueError("matrix must contain finite numbers")
    if np.any(array < 0):
        raise ValueError("matrix must not contain negative counts")
    return array.astype(float, copy=True)


def save_confusion(matrix, true_labels, pred_labels, output_path, *, task=None) -> None:
    """Save a confusion matrix heatmap with per-cell counts.

    ``matrix`` is ``len(true_labels) x len(pred_labels)``. Counts are printed as
    integers exactly as supplied; nothing is normalised or filtered.
    """
    true_labels = [str(label) for label in true_labels]
    pred_labels = [str(label) for label in pred_labels]
    if not true_labels or not pred_labels:
        raise ValueError("labels must not be empty")

    data = _as_matrix(matrix, len(true_labels), len(pred_labels))
    target = _prepare_path(output_path)
    task_name = task or _guess_task(true_labels)

    figure, axes = plt.subplots(figsize=(max(6.0, 1.15 * len(pred_labels) + 2.0), 4.6))
    try:
        peak = float(data.max()) if data.size else 0.0
        image = axes.imshow(data, cmap=_MATRIX_CMAP, vmin=0.0,
                            vmax=max(1.0, peak), aspect="auto")
        figure.colorbar(image, ax=axes, label="frames")

        axes.set_xticks(range(len(pred_labels)))
        axes.set_xticklabels(pred_labels, rotation=45, ha="right")
        axes.set_yticks(range(len(true_labels)))
        axes.set_yticklabels(true_labels)
        axes.set_xlabel("predicted label")
        axes.set_ylabel("true label")

        span = max(1.0, peak)
        for row in range(len(true_labels)):
            for column in range(len(pred_labels)):
                count = int(round(data[row, column]))
                axes.text(column, row, str(count), ha="center", va="center",
                          color="white" if data[row, column] > span / 2.0 else "black",
                          fontsize=10)

        title = "Confusion matrix"
        if task_name:
            title += f" - {task_name.upper()} task"
        axes.set_title(f"{title} (cell values: frames)")

        grid_color = "white" if peak else "black"
        axes.set_xticks(np.arange(-0.5, len(pred_labels), 1), minor=True)
        axes.set_yticks(np.arange(-0.5, len(true_labels), 1), minor=True)
        axes.grid(which="minor", color=grid_color, linewidth=0.8, alpha=0.35)
        axes.tick_params(which="minor", length=0)

        figure.tight_layout()
        figure.savefig(target, dpi=DEFAULT_DPI)
    finally:
        plt.close(figure)


def _numeric_series(values, name: str) -> np.ndarray:
    """Convert a sequence to floats, mapping missing or unusable entries to NaN."""
    result = []
    for item in values:
        if item is None or isinstance(item, bool) or not isinstance(item, Real):
            result.append(np.nan)
            continue
        number = float(item)
        result.append(number if math.isfinite(number) else np.nan)
    array = np.asarray(result, dtype=float)
    if array.size == 0:
        raise ValueError(f"{name} must not be empty")
    return array


def _threshold_pair(threshold) -> tuple[float, float]:
    """Accept a single symmetric value or an explicit (low, high) pair.

    A single value means "+/- threshold", so the pair is formed symmetrically
    and then ordered, which makes a negative input behave the same way.
    """
    if isinstance(threshold, (list, tuple)):
        if len(threshold) != 2:
            raise ValueError("threshold pair must have two entries")
        low, high = (float(item) for item in threshold)
    else:
        if isinstance(threshold, bool) or not isinstance(threshold, Real):
            raise ValueError("threshold must be numeric")
        span = float(threshold)
        low, high = -span, span
    if not (math.isfinite(low) and math.isfinite(high)):
        raise ValueError("threshold must be finite")
    if low > high:
        low, high = high, low
    return low, high


def save_feature_curve(timestamps, features, threshold, output_path, *, task=None) -> None:
    """Save the feature trace with its decision thresholds.

    Missing features become NaN so the line breaks instead of interpolating
    across UNKNOWN or LOST frames. The threshold band is drawn, never applied:
    labels are computed in ``motion.py``, not here.
    """
    times = _numeric_series(timestamps, "timestamps")
    values = _numeric_series(features, "features")
    if times.size != values.size:
        raise ValueError("timestamps and features must have the same length")
    if np.all(np.isnan(times)):
        raise ValueError("timestamps must contain at least one usable value")

    low, high = _threshold_pair(threshold)
    target = _prepare_path(output_path)
    task_name = task

    figure, axes = plt.subplots(figsize=(7.5, 4.2))
    try:
        axes.plot(times, values, color=_CURVE_COLOR, linewidth=1.4, label="feature")
        axes.axhline(0.0, color=_ZERO_COLOR, linewidth=0.9, linestyle="-")
        axes.axhline(high, color=_THRESHOLD_COLOR, linewidth=1.0, linestyle="--",
                     label=f"+{high:g}")
        axes.axhline(low, color=_THRESHOLD_COLOR, linewidth=1.0, linestyle="--",
                     label=f"{low:g}")
        axes.fill_between(times, low, high, color=_THRESHOLD_COLOR, alpha=0.08)

        axes.set_xlabel("time (s)")
        axes.set_ylabel("feature (dimensionless)")
        title = "Feature curve"
        if task_name:
            title += f" - {str(task_name).upper()} task"
        axes.set_title(f"{title}; dashed lines are the decision thresholds")
        axes.legend(loc="best", fontsize=9)
        axes.grid(True, linewidth=0.4, alpha=0.4)

        figure.tight_layout()
        figure.savefig(target, dpi=DEFAULT_DPI)
    finally:
        plt.close(figure)
