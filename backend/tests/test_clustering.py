from src.resolution.clustering import cluster_matches
from src.resolution.conflict_detection import detect_conflicts


def test_basic_clustering():
    """Simple pairs form expected clusters."""
    pairs = [
        (0, 1, "match"),
        (2, 3, "match"),
        (4, 5, "non_match"),
    ]
    clusters = cluster_matches(pairs)

    assert len(clusters) == 2
    # Both clusters have size 2
    assert all(c["size"] == 2 for c in clusters)
    # Labels start at 1
    labels = {c["cluster_label"] for c in clusters}
    assert labels == {1, 2}


def test_transitive_clustering():
    """A-B match and B-C match puts A, B, C in same cluster."""
    pairs = [
        (0, 1, "match"),
        (1, 2, "match"),
    ]
    clusters = cluster_matches(pairs)

    assert len(clusters) == 1
    assert clusters[0]["size"] == 3
    assert sorted(clusters[0]["record_indices"]) == [0, 1, 2]


def test_non_matches_excluded():
    """Non-match pairs don't form edges."""
    pairs = [
        (0, 1, "non_match"),
        (2, 3, "possible"),
    ]
    clusters = cluster_matches(pairs)

    assert len(clusters) == 0


def test_sorted_by_size_descending():
    """Largest cluster gets label 1."""
    pairs = [
        (0, 1, "match"),
        (10, 11, "match"),
        (10, 12, "match"),
        (10, 13, "match"),
    ]
    clusters = cluster_matches(pairs)

    assert len(clusters) == 2
    assert clusters[0]["cluster_label"] == 1
    assert clusters[0]["size"] == 4


def test_empty_pairs():
    """Empty input produces empty output."""
    assert cluster_matches([]) == []


def test_no_conflict():
    """Cluster with no non-match pairs inside has no conflict."""
    pairs = [
        (0, 1, "match"),
        (1, 2, "match"),
    ]
    clusters = cluster_matches(pairs)
    results = detect_conflicts(pairs, clusters)

    assert len(results) == 1
    assert results[0]["has_conflict"] is False
    assert results[0]["conflict_details"] is None


def test_transitive_conflict():
    """A-B match, B-C match, but A-C non_match is a conflict."""
    pairs = [
        (0, 1, "match"),
        (1, 2, "match"),
        (0, 2, "non_match"),
    ]
    clusters = cluster_matches(pairs)
    results = detect_conflicts(pairs, clusters)

    assert len(results) == 1
    assert results[0]["has_conflict"] is True
    assert "non_match" in results[0]["conflict_details"]


def test_conflict_detection_multiple_clusters():
    """Conflict detection reports per-cluster."""
    pairs = [
        (0, 1, "match"),
        (2, 3, "match"),
        (2, 3, "non_match"),  # conflict in cluster 2
    ]
    clusters = cluster_matches(pairs)
    results = detect_conflicts(pairs, clusters)

    conflict_clusters = [r for r in results if r["has_conflict"]]
    no_conflict = [r for r in results if not r["has_conflict"]]

    assert len(conflict_clusters) == 1
    assert len(no_conflict) == 1
