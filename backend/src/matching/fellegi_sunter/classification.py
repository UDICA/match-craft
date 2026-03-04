from dataclasses import dataclass

import numpy as np


@dataclass
class ClassificationResult:
    """Result of Fellegi-Sunter threshold classification."""

    classifications: list[str]  # "match", "non_match", "uncertain"
    upper_threshold: float
    lower_threshold: float
    match_count: int = 0
    non_match_count: int = 0
    uncertain_count: int = 0


def classify_pairs(
    scores: np.ndarray,
    upper_threshold: float | None = None,
    lower_threshold: float | None = None,
) -> ClassificationResult:
    """Classify pairs into match/non_match/uncertain based on scores.

    If thresholds are not provided, they are automatically computed
    from the score distribution.
    """
    if len(scores) == 0:
        return ClassificationResult(
            classifications=[],
            upper_threshold=0.0,
            lower_threshold=0.0,
        )

    if upper_threshold is None or lower_threshold is None:
        upper_threshold, lower_threshold = auto_thresholds(scores)

    classifications = []
    match_count = 0
    non_match_count = 0
    uncertain_count = 0

    for score in scores:
        if score >= upper_threshold:
            classifications.append("match")
            match_count += 1
        elif score <= lower_threshold:
            classifications.append("non_match")
            non_match_count += 1
        else:
            classifications.append("uncertain")
            uncertain_count += 1

    return ClassificationResult(
        classifications=classifications,
        upper_threshold=upper_threshold,
        lower_threshold=lower_threshold,
        match_count=match_count,
        non_match_count=non_match_count,
        uncertain_count=uncertain_count,
    )


def auto_thresholds(
    scores: np.ndarray,
) -> tuple[float, float]:
    """Automatically determine classification thresholds.

    Uses percentile-based heuristics on the score distribution:
    - Upper threshold: 80th percentile (top ~20% are matches)
    - Lower threshold: 30th percentile (bottom ~30% are non-matches)

    Falls back to even thirds if the distribution is too narrow.
    """
    if len(scores) == 0:
        return 0.0, 0.0

    score_range = float(np.max(scores) - np.min(scores))

    if score_range < 1e-10:
        # All scores identical — can't separate
        mid = float(np.mean(scores))
        return mid + 0.1, mid - 0.1

    upper = float(np.percentile(scores, 80))
    lower = float(np.percentile(scores, 30))

    # Ensure upper > lower with reasonable gap
    if upper - lower < score_range * 0.1:
        mid = float(np.median(scores))
        gap = score_range * 0.15
        upper = mid + gap
        lower = mid - gap

    return upper, lower
