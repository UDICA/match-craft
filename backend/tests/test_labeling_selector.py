import numpy as np

from src.matching.labeling.selector import select_labeling_set


def test_basic_selection():
    """Labeling set has items from all three buckets."""
    classifications = (
        ["match"] * 30
        + ["non_match"] * 30
        + ["uncertain"] * 40
    )
    scores = np.linspace(0, 10, len(classifications))
    result = select_labeling_set(classifications, scores, total_size=30)

    sources = {s["source"] for s in result}
    assert "high_confidence_match" in sources
    assert "high_confidence_non_match" in sources
    assert "uncertain" in sources
    assert len(result) == 30


def test_total_size_cap():
    """Total size is capped at the number of pairs available."""
    classifications = ["match"] * 5 + ["non_match"] * 5
    scores = np.arange(10, dtype=float)
    result = select_labeling_set(classifications, scores, total_size=100)

    assert len(result) <= 10


def test_empty_input():
    """Empty classification list returns empty selection."""
    result = select_labeling_set([], np.array([]), total_size=10)
    assert result == []


def test_all_matches():
    """When all pairs are matches, selection still works."""
    classifications = ["match"] * 20
    scores = np.linspace(5, 10, 20)
    result = select_labeling_set(classifications, scores, total_size=10)

    assert len(result) == 10
    assert all(s["source"] == "high_confidence_match" for s in result)


def test_all_non_matches():
    """When all pairs are non-matches, selection still works."""
    classifications = ["non_match"] * 20
    scores = np.linspace(-5, 0, 20)
    result = select_labeling_set(classifications, scores, total_size=10)

    assert len(result) == 10
    assert all(s["source"] == "high_confidence_non_match" for s in result)


def test_all_uncertain():
    """When all pairs are uncertain, selection still works."""
    classifications = ["uncertain"] * 20
    scores = np.linspace(2, 5, 20)
    result = select_labeling_set(classifications, scores, total_size=10)

    assert len(result) == 10
    assert all(s["source"] == "uncertain" for s in result)


def test_proportions_approximately_correct():
    """Selection proportions roughly follow 30/30/40 split."""
    classifications = (
        ["match"] * 100
        + ["non_match"] * 100
        + ["uncertain"] * 100
    )
    scores = np.linspace(0, 20, 300)
    result = select_labeling_set(classifications, scores, total_size=100)

    sources = [s["source"] for s in result]
    n_match = sources.count("high_confidence_match")
    n_non = sources.count("high_confidence_non_match")
    n_unc = sources.count("uncertain")

    # Allow some margin for rounding
    assert 25 <= n_match <= 35
    assert 25 <= n_non <= 35
    assert 35 <= n_unc <= 45
    assert n_match + n_non + n_unc == 100


def test_redistribution_when_bucket_small():
    """Shortfall in one bucket is redistributed to others."""
    # Only 2 matches, but asking for 30 total
    classifications = (
        ["match"] * 2
        + ["non_match"] * 50
        + ["uncertain"] * 50
    )
    scores = np.linspace(0, 10, len(classifications))
    result = select_labeling_set(classifications, scores, total_size=30)

    sources = [s["source"] for s in result]
    n_match = sources.count("high_confidence_match")
    # Only 2 matches available
    assert n_match == 2
    # Total should still be 30 (redistributed)
    assert len(result) == 30


def test_unique_pair_indices():
    """No duplicate pair indices in the selection."""
    classifications = (
        ["match"] * 20
        + ["non_match"] * 20
        + ["uncertain"] * 20
    )
    scores = np.linspace(0, 10, 60)
    result = select_labeling_set(classifications, scores, total_size=30)

    indices = [s["pair_index"] for s in result]
    assert len(indices) == len(set(indices))


def test_matches_selected_by_highest_score():
    """High-confidence matches should come from the top of the score range."""
    classifications = ["match"] * 10 + ["non_match"] * 10
    scores = np.arange(20, dtype=float)
    result = select_labeling_set(classifications, scores, total_size=10)

    match_indices = [
        s["pair_index"] for s in result
        if s["source"] == "high_confidence_match"
    ]
    # Match indices are 0-9, and highest scores should be selected first
    if match_indices:
        # The selected match indices should include the highest-scoring ones
        assert max(match_indices) == 9  # index 9 has score 9.0 (highest match)
