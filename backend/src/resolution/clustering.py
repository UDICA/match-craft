"""Graph-based connected component clustering for matched record pairs.

Matched pairs (record_a_idx, record_b_idx, classification) are used to build an undirected
graph where nodes are record indices and edges represent confirmed matches.  Connected
components of that graph form the duplicate clusters.  Pairs classified as "non_match" or
"possible" are never added as edges — only "match" pairs create edges.
"""

from __future__ import annotations

import networkx as nx


def cluster_matches(
    pairs: list[tuple[int, int, str]],
) -> list[dict]:
    """Build duplicate clusters from classified record pairs.

    Only pairs with ``final_classification == "match"`` are included as graph edges.
    Isolated nodes (records not involved in any confirmed match) are excluded from the
    output.  Clusters are numbered starting from 1 and sorted by size in descending order.

    Args:
        pairs: A sequence of ``(record_a_idx, record_b_idx, final_classification)`` tuples.
            ``final_classification`` must be one of ``"match"``, ``"non_match"``, or
            ``"possible"``.

    Returns:
        A list of cluster dicts, each containing:
            - ``cluster_label`` (int): 1-based cluster identifier, assigned after sorting
              by size descending so the largest cluster is always cluster 1.
            - ``record_indices`` (list[int]): Sorted list of record indices that belong to
              this cluster.
            - ``size`` (int): Number of records in the cluster.

    Examples:
        >>> pairs = [
        ...     (0, 1, "match"),
        ...     (1, 2, "match"),
        ...     (3, 4, "match"),
        ...     (5, 6, "non_match"),
        ... ]
        >>> clusters = cluster_matches(pairs)
        >>> clusters[0]  # largest cluster (3 records)
        {'cluster_label': 1, 'record_indices': [0, 1, 2], 'size': 3}
    """
    graph: nx.Graph = nx.Graph()

    for record_a, record_b, classification in pairs:
        if classification == "match":
            graph.add_edge(record_a, record_b)

    # Extract only multi-node components (single isolated nodes are not duplicates).
    raw_components: list[set[int]] = [
        component
        for component in nx.connected_components(graph)
        if len(component) > 1
    ]

    # Sort by size descending so the largest cluster receives label 1.
    raw_components.sort(key=len, reverse=True)

    clusters: list[dict] = [
        {
            "cluster_label": label,
            "record_indices": sorted(component),
            "size": len(component),
        }
        for label, component in enumerate(raw_components, start=1)
    ]

    return clusters
