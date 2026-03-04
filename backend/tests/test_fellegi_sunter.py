import numpy as np
import pandas as pd

from src.matching.fellegi_sunter.classification import (
    auto_thresholds,
    classify_pairs,
)
from src.matching.fellegi_sunter.em_estimation import (
    estimate_m_u_probabilities,
)
from src.matching.fellegi_sunter.scoring import (
    compute_match_weights,
    score_all_pairs,
    score_pair,
)


def _run_full_pipeline():
    """Helper: run EM + scoring on synthetic data."""
    rng = np.random.default_rng(42)
    rows = []
    for _ in range(50):
        rows.append({
            "name_jw": rng.uniform(0.85, 1.0),
            "email_exact": rng.random() > 0.3,
        })
    for _ in range(450):
        rows.append({
            "name_jw": rng.uniform(0.0, 0.5),
            "email_exact": rng.random() > 0.95,
        })
    fm = pd.DataFrame(rows)
    em = estimate_m_u_probabilities(fm)
    weights = compute_match_weights(em)
    scores = score_all_pairs(fm, weights)
    return fm, em, weights, scores


def test_weights_positive_for_agree():
    _, em, weights, _ = _run_full_pipeline()
    for feat in weights.agree_weights:
        assert weights.agree_weights[feat] > 0, (
            f"Agree weight for {feat} should be positive"
        )


def test_weights_negative_for_disagree():
    _, em, weights, _ = _run_full_pipeline()
    for feat in weights.disagree_weights:
        assert weights.disagree_weights[feat] < 0, (
            f"Disagree weight for {feat} should be negative"
        )


def test_match_scores_higher():
    """Scores for synthetic matches should be higher than non-matches."""
    _, _, _, scores = _run_full_pipeline()
    match_scores = scores[:50]
    non_match_scores = scores[50:]
    assert np.mean(match_scores) > np.mean(non_match_scores)


def test_score_single_pair():
    _, _, weights, _ = _run_full_pipeline()
    high_sim = {"name_jw": 0.95, "email_exact": True}
    low_sim = {"name_jw": 0.2, "email_exact": False}
    assert score_pair(high_sim, weights) > score_pair(low_sim, weights)


def test_classify_pairs_counts():
    _, _, _, scores = _run_full_pipeline()
    result = classify_pairs(scores)
    total = (
        result.match_count
        + result.non_match_count
        + result.uncertain_count
    )
    assert total == len(scores)
    assert len(result.classifications) == len(scores)


def test_classify_with_explicit_thresholds():
    scores = np.array([10.0, 5.0, 0.0, -5.0, -10.0])
    result = classify_pairs(scores, upper_threshold=7.0, lower_threshold=-3.0)
    assert result.classifications[0] == "match"
    assert result.classifications[2] == "uncertain"
    assert result.classifications[4] == "non_match"


def test_auto_thresholds():
    scores = np.array([
        10, 9, 8, 7, 6, 5, 4, 3, 2, 1,
        0, -1, -2, -3, -4, -5, -6, -7, -8, -9,
    ])
    upper, lower = auto_thresholds(scores)
    assert upper > lower
    assert upper > 0
    assert lower < 5


def test_classify_empty():
    result = classify_pairs(np.array([]))
    assert result.classifications == []
    assert result.match_count == 0
