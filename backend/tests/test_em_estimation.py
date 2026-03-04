import numpy as np
import pandas as pd

from src.matching.fellegi_sunter.em_estimation import (
    estimate_m_u_probabilities,
)


def _make_synthetic_features(
    n_matches: int = 50, n_non_matches: int = 450,
) -> pd.DataFrame:
    """Create synthetic feature data with known match/non-match structure.

    Matches have high agreement, non-matches have low agreement.
    """
    rng = np.random.default_rng(42)

    rows = []
    # Matches: high similarity
    for _ in range(n_matches):
        rows.append({
            "name_jaro_winkler": rng.uniform(0.85, 1.0),
            "name_exact": rng.random() > 0.3,
            "email_exact": rng.random() > 0.4,
            "city_jaro_winkler": rng.uniform(0.8, 1.0),
        })
    # Non-matches: low similarity
    for _ in range(n_non_matches):
        rows.append({
            "name_jaro_winkler": rng.uniform(0.0, 0.5),
            "name_exact": rng.random() > 0.95,
            "email_exact": rng.random() > 0.98,
            "city_jaro_winkler": rng.uniform(0.0, 0.4),
        })

    return pd.DataFrame(rows)


def test_em_converges():
    fm = _make_synthetic_features()
    result = estimate_m_u_probabilities(fm)
    assert result.converged
    assert result.iterations < 100


def test_m_greater_than_u():
    """m probabilities should be higher than u for informative features."""
    fm = _make_synthetic_features()
    result = estimate_m_u_probabilities(fm)

    for feat in result.m_probs:
        m = result.m_probs[feat]
        u = result.u_probs[feat]
        # m should generally be > u for features that distinguish
        # matches from non-matches
        assert m > u, f"m ({m}) should be > u ({u}) for {feat}"


def test_p_match_reasonable():
    """Estimated match proportion should be near the true proportion."""
    fm = _make_synthetic_features(
        n_matches=50, n_non_matches=450,
    )
    result = estimate_m_u_probabilities(fm)
    # True proportion is 50/500 = 0.1
    # EM estimate should be in a reasonable range
    assert 0.01 < result.p_match < 0.5


def test_empty_features():
    fm = pd.DataFrame()
    result = estimate_m_u_probabilities(fm)
    assert result.m_probs == {}
    assert result.u_probs == {}


def test_skips_missing_flags():
    """Should skip _either_missing columns."""
    fm = pd.DataFrame({
        "name_jaro_winkler": [0.9, 0.1, 0.95, 0.2],
        "name_either_missing": [False, False, False, True],
    })
    result = estimate_m_u_probabilities(fm)
    assert "name_either_missing" not in result.m_probs
    assert "name_jaro_winkler" in result.m_probs
