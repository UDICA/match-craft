"""Feature importance extraction for the trained LightGBM classifier.

LightGBM tracks two complementary importance measures:

- ``"gain"``  — total gain (reduction in the objective) attributable to each
  feature across all trees.  This is the default and is generally more
  meaningful for understanding *which features drive predictions* because it
  weights splits by how much they actually improve the objective, not just
  how often a feature was chosen.

- ``"split"`` — number of times each feature is used as a split point.
  Useful as a secondary sanity check; a feature with high gain but low split
  count is doing a lot of work in a few key trees, whereas a feature with
  high split count but low gain is being used frequently but not contributing
  much.

The sorted output is consumed by the frontend's feature importance bar chart
(``FeatureImportance.tsx``) and by the audit trail export.
"""

from __future__ import annotations

import logging

import numpy as np

logger = logging.getLogger(__name__)

_VALID_IMPORTANCE_TYPES = {"gain", "split"}


def extract_feature_importance(
    model,  # lgb.LGBMClassifier — kept untyped to avoid a hard import at module level
    feature_names: list[str],
    importance_type: str = "gain",
) -> list[dict[str, float | str]]:
    """Extract and rank feature importances from a trained LightGBM classifier.

    Args:
        model: A fitted ``lgb.LGBMClassifier`` instance.  The function reads
            ``model.feature_importances_`` after temporarily setting the
            ``importance_type`` attribute, which is the standard LightGBM
            sklearn API.
        feature_names: Ordered list of feature names corresponding to the
            columns used during training (i.e. ``MatchClassifier.feature_names``).
            Must be the same length as ``model.feature_importances_``.
        importance_type: Which importance measure to extract — ``"gain"``
            (default) or ``"split"``.

    Returns:
        List of dictionaries sorted in descending order of importance::

            [
                {"feature": "email_exact",          "importance": 412.7},
                {"feature": "phone_digit_overlap",  "importance": 287.3},
                ...
            ]

        Features with zero importance are included so callers have the full
        picture of which features the model never used.

    Raises:
        ValueError: If *importance_type* is not ``"gain"`` or ``"split"``, or
            if *feature_names* has a different length than the model's
            importance array.
        RuntimeError: If the model does not expose ``feature_importances_``
            (i.e. it has not been fitted).
    """
    if importance_type not in _VALID_IMPORTANCE_TYPES:
        raise ValueError(
            f"importance_type must be one of {sorted(_VALID_IMPORTANCE_TYPES)}; "
            f"got '{importance_type}'."
        )

    # Temporarily override the importance type on the underlying Booster so
    # that ``feature_importances_`` returns the requested measure.
    original_type: str | None = getattr(model, "importance_type", None)
    try:
        model.importance_type = importance_type
        raw: np.ndarray = model.feature_importances_
    finally:
        # Always restore to avoid surprising the caller.
        if original_type is not None:
            model.importance_type = original_type
        elif hasattr(model, "importance_type"):
            # Attribute did not exist before; remove what we added.
            try:
                del model.importance_type
            except AttributeError:
                pass

    if raw is None:
        raise RuntimeError(
            "model.feature_importances_ is None — the model may not have been "
            "fitted yet."
        )

    raw_arr = np.asarray(raw, dtype=float)

    if len(feature_names) != len(raw_arr):
        raise ValueError(
            f"feature_names has {len(feature_names)} entries but the model has "
            f"{len(raw_arr)} features.  They must match."
        )

    paired = sorted(
        zip(feature_names, raw_arr.tolist()),
        key=lambda item: item[1],
        reverse=True,
    )

    result: list[dict[str, float | str]] = [
        {"feature": name, "importance": score} for name, score in paired
    ]

    # Log the top-5 for quick diagnosis during development / debugging.
    top_n = min(5, len(result))
    top_summary = ", ".join(
        f"{r['feature']}={r['importance']:.1f}" for r in result[:top_n]
    )
    logger.debug(
        "Feature importances (%s) — top %d: %s", importance_type, top_n, top_summary
    )

    return result
