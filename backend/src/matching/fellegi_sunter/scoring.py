import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src.matching.fellegi_sunter.em_estimation import EMResult


@dataclass
class MatchWeights:
    """Per-feature match weights (log2 likelihood ratios)."""

    agree_weights: dict[str, float] = field(default_factory=dict)
    disagree_weights: dict[str, float] = field(default_factory=dict)


def compute_match_weights(em_result: EMResult) -> MatchWeights:
    """Compute match weights from EM-estimated m/u probabilities.

    For each feature:
    - agree_weight = log2(m / u): evidence for match when fields agree
    - disagree_weight = log2((1-m) / (1-u)): evidence when fields disagree
    """
    weights = MatchWeights()

    for feat in em_result.m_probs:
        m = em_result.m_probs[feat]
        u = em_result.u_probs.get(feat, 0.01)

        # Clamp to avoid log(0)
        m = max(min(m, 0.999), 0.001)
        u = max(min(u, 0.999), 0.001)

        weights.agree_weights[feat] = math.log2(m / u)
        weights.disagree_weights[feat] = math.log2(
            (1 - m) / (1 - u),
        )

    return weights


def score_pair(
    features: dict[str, float | int | bool | None],
    weights: MatchWeights,
    agreement_threshold: float = 0.85,
) -> float:
    """Compute the Fellegi-Sunter composite score for a single pair.

    Sums agree/disagree weights across all features present in the
    weight table.
    """
    score = 0.0

    for feat in weights.agree_weights:
        val = features.get(feat)
        if val is None:
            continue

        agrees = _feature_agrees(val, agreement_threshold)

        if agrees:
            score += weights.agree_weights[feat]
        else:
            score += weights.disagree_weights[feat]

    return score


def score_all_pairs(
    feature_matrix: pd.DataFrame,
    weights: MatchWeights,
    agreement_threshold: float = 0.85,
) -> np.ndarray:
    """Compute FS scores for all pairs in the feature matrix."""
    n = len(feature_matrix)
    scores = np.zeros(n)

    for i in range(n):
        row = feature_matrix.iloc[i]
        scores[i] = score_pair(
            row.to_dict(), weights, agreement_threshold,
        )

    return scores


def _feature_agrees(
    value: float | int | bool | None,
    threshold: float,
) -> bool:
    """Determine if a feature value represents agreement."""
    if value is None:
        return False
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return float(value) >= threshold
    return False
