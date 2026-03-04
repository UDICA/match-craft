"""CSV export utilities for deduplicated and full-dataset outputs."""

from __future__ import annotations

import pandas as pd


def export_deduplicated(
    df: pd.DataFrame,
    clusters: list[dict],
    golden_records: list[dict],
    columns: list[str],
) -> pd.DataFrame:
    """Build a deduplicated export containing one row per entity.

    For each cluster the golden record is used as the canonical representative.
    Records that belong to no cluster are included as-is. The result contains
    only the requested columns plus a ``cluster_id`` column.

    Args:
        df: Original source DataFrame (integer-indexed 0..N-1).
        clusters: List of cluster dicts, each with keys:
            - ``cluster_label`` (int): numeric cluster identifier.
            - ``record_indices`` (list[int]): row indices of member records.
        golden_records: List of golden-record dicts, each with keys:
            - ``cluster_label`` (int): matches a label in *clusters*.
            - ``golden_record`` (dict): field-value mapping for the merged row.
        columns: Column names to include in the output.

    Returns:
        DataFrame with *columns* plus ``cluster_id``. Clustered entities are
        represented by their golden record; unclustered records appear as-is
        with ``cluster_id`` set to ``None``.
    """
    # Index golden records by cluster label for O(1) lookup.
    golden_by_label: dict[int, dict] = {
        gr["cluster_label"]: gr["golden_record"] for gr in golden_records
    }

    # Track which record indices are absorbed into a cluster.
    clustered_indices: set[int] = set()
    for cluster in clusters:
        clustered_indices.update(cluster["record_indices"])

    rows: list[dict] = []

    # One row per cluster — the golden record.
    for cluster in clusters:
        label = cluster["cluster_label"]
        golden = golden_by_label.get(label, {})

        row: dict = {}
        for col in columns:
            row[col] = golden.get(col)
        row["cluster_id"] = label
        rows.append(row)

    # One row per unclustered record — pass-through.
    unclustered_mask = ~df.index.isin(clustered_indices)
    unclustered_df = df.loc[unclustered_mask, [c for c in columns if c in df.columns]].copy()
    unclustered_df["cluster_id"] = None

    # Add any columns that exist in *columns* but not in df (fill with None).
    for col in columns:
        if col not in unclustered_df.columns:
            unclustered_df[col] = None

    golden_df = pd.DataFrame(rows, columns=[*columns, "cluster_id"])
    result = pd.concat([golden_df, unclustered_df[[*columns, "cluster_id"]]], ignore_index=True)
    return result


def export_full(df: pd.DataFrame, clusters: list[dict]) -> pd.DataFrame:
    """Append cluster metadata columns to the original DataFrame.

    Every row in the original data is preserved. Two columns are added:

    * ``cluster_id``: the cluster label if the record belongs to a cluster
      with at least one other member, otherwise ``None``.
    * ``is_duplicate``: ``True`` for any record in a cluster of size > 1,
      ``False`` for singletons and unclustered records.

    Args:
        df: Original source DataFrame (integer-indexed 0..N-1).
        clusters: List of cluster dicts, each with keys:
            - ``cluster_label`` (int): numeric cluster identifier.
            - ``record_indices`` (list[int]): row indices of member records.

    Returns:
        Copy of *df* with ``cluster_id`` and ``is_duplicate`` columns appended.
    """
    result = df.copy()
    result["cluster_id"] = None
    result["is_duplicate"] = False

    for cluster in clusters:
        label = cluster["cluster_label"]
        indices = cluster["record_indices"]
        is_dup = len(indices) > 1

        valid_indices = [i for i in indices if i in result.index]
        if not valid_indices:
            continue

        result.loc[valid_indices, "cluster_id"] = label
        result.loc[valid_indices, "is_duplicate"] = is_dup

    return result
