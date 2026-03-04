"""Probability calibration for match scores.

LightGBM generally produces well-calibrated probabilities, but on small
labeled sets the estimates can drift.  This module provides a lightweight
isotonic-regression-based calibration step that can be applied when the
Brier score suggests miscalibration.

Usage is intentionally kept separate from the main classifier so calibration
can be toggled on or off without touching the training logic.
"""

from __future__ import annotations

import logging

import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import brier_score_loss

logger = logging.getLogger(__name__)


def calibrate_probabilities(
    probabilities: np.ndarray,
    y_true: np.ndarray,
    method: str = "isotonic",
) -> np.ndarray:
    """Calibrate predicted match probabilities using isotonic regression.

    Isotonic regression is preferred over Platt scaling for record linkage
    because the score distribution is often non-sigmoidal — there tends to be
    a cluster of near-certain matches, a cluster of near-certain non-matches,
    and a smaller uncertain middle.  Isotonic regression is non-parametric and
    adapts to this shape without assuming a logistic curve.

    The calibrator is fitted on the same predictions it transforms (i.e., it
    corrects systematic bias in the existing scores).  This is appropriate when
    you do not have a separate held-out calibration set, which is common with
    the small labeled sets typical in record linkage.

    Args:
        probabilities: 1-D array of raw predicted probabilities in [0, 1],
            as returned by ``MatchClassifier.predict_proba()``.
        y_true: 1-D binary array of ground-truth labels (1 = match,
            0 = non-match), aligned with *probabilities*.
        method: Calibration method.  Currently only ``"isotonic"`` is
            supported.  Passing any other value raises ``ValueError``.

    Returns:
        1-D array of calibrated probabilities clipped to [0, 1], same
        length as *probabilities*.

    Raises:
        ValueError: If *method* is not ``"isotonic"``, or if the input
            arrays have different lengths.
    """
    probabilities = np.asarray(probabilities, dtype=float)
    y_true = np.asarray(y_true, dtype=float)

    if probabilities.shape != y_true.shape:
        raise ValueError(
            f"probabilities and y_true must have the same shape; "
            f"got {probabilities.shape} vs {y_true.shape}."
        )

    if method != "isotonic":
        raise ValueError(
            f"Unsupported calibration method '{method}'.  "
            "Only 'isotonic' is currently implemented."
        )

    brier_before = brier_score_loss(y_true, probabilities)

    # IsotonicRegression with out_of_bounds="clip" ensures that predictions
    # for unseen probability values (outside the training range) are clipped
    # to the boundary values rather than extrapolated.
    ir = IsotonicRegression(out_of_bounds="clip")
    calibrated = ir.fit_transform(probabilities, y_true)
    calibrated = np.clip(calibrated, 0.0, 1.0)

    brier_after = brier_score_loss(y_true, calibrated)
    logger.info(
        "Probability calibration (isotonic): Brier score %.4f -> %.4f",
        brier_before,
        brier_after,
    )

    return calibrated


def calibration_metrics(
    probabilities: np.ndarray,
    y_true: np.ndarray,
) -> dict[str, float]:
    """Compute metrics that describe how well-calibrated the probabilities are.

    A perfectly calibrated model has a Brier score of 0.  A model that always
    predicts the base rate has a Brier score equal to ``p * (1 - p)`` where
    *p* is the prevalence of matches.  Scores well below this reference value
    indicate the model is genuinely discriminating.

    Args:
        probabilities: 1-D array of predicted match probabilities in [0, 1].
        y_true: 1-D binary array of ground-truth labels aligned with
            *probabilities*.

    Returns:
        Dictionary with:
            - ``"brier_score"`` — mean squared probability error (lower is
              better; 0 is perfect, 0.25 is a no-skill baseline for balanced
              classes).
    """
    probabilities = np.asarray(probabilities, dtype=float)
    y_true = np.asarray(y_true, dtype=float)

    brier = float(brier_score_loss(y_true, probabilities))
    return {"brier_score": brier}
