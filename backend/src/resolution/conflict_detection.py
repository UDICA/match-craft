"""Conflict detection for duplicate clusters.

A conflict exists when two records belong to the same cluster (connected via a chain of
confirmed matches) but a direct pair comparison classified them as "non_match".  This can
happen because matching is transitive: A matches B and B matches C places A and C in the
same cluster even if A vs C was scored as a non-match.

These conflicts should be flagged for manual review before the cluster is merged into a
golden record.
"""

from __future__ import annotations


def detect_conflicts(
    pairs: list[tuple[int, int, str]],
    clusters: list[dict],
) -> list[dict]:
    """Check each cluster for internally conflicting pair classifications.

    For every cluster, the function inspects all evaluated pairs whose both endpoints
    belong to that cluster.  If any such pair carries a ``"non_match"`` classification
    the cluster is flagged as conflicted and the offending pairs are described in
    ``conflict_details``.

    Args:
        pairs: A sequence of ``(record_a_idx, record_b_idx, final_classification)`` tuples
            covering all evaluated pairs.  ``final_classification`` is one of ``"match"``,
            ``"non_match"``, or ``"possible"``.
        clusters: The output of :func:`~matching.resolution.clustering.cluster_matches` —
            a list of dicts with keys ``"cluster_label"``, ``"record_indices"``, and
            ``"size"``.

    Returns:
        A list of conflict-report dicts, one per cluster, each containing:
            - ``cluster_label`` (int): Matches the ``cluster_label`` in the input clusters.
            - ``has_conflict`` (bool): ``True`` when at least one intra-cluster pair is
              classified as ``"non_match"``.
            - ``conflict_details`` (str | None): Human-readable description of the
              conflicting pairs, or ``None`` when ``has_conflict`` is ``False``.

    Examples:
        >>> pairs = [
        ...     (0, 1, "match"),
        ...     (1, 2, "match"),
        ...     (0, 2, "non_match"),  # transitive conflict
        ... ]
        >>> clusters = [{"cluster_label": 1, "record_indices": [0, 1, 2], "size": 3}]
        >>> results = detect_conflicts(pairs, clusters)
        >>> results[0]["has_conflict"]
        True
        >>> results[0]["conflict_details"]  # doctest: +NORMALIZE_WHITESPACE
        'Cluster 1: pair (0, 2) classified as non_match despite both records being in the
        same cluster.'
    """
    results: list[dict] = []

    for cluster in clusters:
        label: int = cluster["cluster_label"]
        member_set: set[int] = set(cluster["record_indices"])

        conflicting_pairs: list[tuple[int, int]] = [
            (record_a, record_b)
            for record_a, record_b, classification in pairs
            if classification == "non_match"
            and record_a in member_set
            and record_b in member_set
        ]

        if conflicting_pairs:
            pair_descriptions = ", ".join(
                f"({a}, {b})" for a, b in conflicting_pairs
            )
            if len(conflicting_pairs) == 1:
                (a, b) = conflicting_pairs[0]
                detail: str | None = (
                    f"Cluster {label}: pair ({a}, {b}) classified as non_match"
                    f" despite both records being in the same cluster."
                )
            else:
                detail = (
                    f"Cluster {label}: {len(conflicting_pairs)} pairs classified as"
                    f" non_match despite both records being in the same cluster:"
                    f" {pair_descriptions}."
                )
            results.append(
                {
                    "cluster_label": label,
                    "has_conflict": True,
                    "conflict_details": detail,
                }
            )
        else:
            results.append(
                {
                    "cluster_label": label,
                    "has_conflict": False,
                    "conflict_details": None,
                }
            )

    return results
