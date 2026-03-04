"""Golden record generation for duplicate clusters.

For each cluster of records confirmed to be the same entity, this module selects a single
"best" value for every field according to a configurable merge strategy.  The result is a
golden record — a merged, de-duplicated representation of the entity that can be exported
or stored in place of the originals.

Supported strategies:

- ``most_complete``: prefer the longest non-null value per field (maximises information).
- ``most_recent``: prefer the value from the last record in the list (caller is responsible
  for ordering records by recency before passing them in).  Falls back to ``most_complete``
  when all values are null.
- ``most_frequent``: prefer the value that appears most often across the cluster records.
  Ties are broken by first occurrence order.
- ``primary_source``: prefer the value from the record at a designated index (typically the
  more-trusted data source in a cross-matching scenario).  Falls back to ``most_complete``
  when the primary-source value is null.
"""

from __future__ import annotations

from collections import Counter

import pandas as pd

from src.models import MergeStrategy

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _is_missing(value: object) -> bool:
    """Return True when *value* should be treated as absent.

    Args:
        value: Any field value from a record dict.

    Returns:
        ``True`` for ``None``, ``float('nan')``, and empty / whitespace-only strings.
    """
    if value is None:
        return True
    if isinstance(value, float) and pd.isna(value):
        return True
    if isinstance(value, str) and not value.strip():
        return True
    return False


def _non_null_values(records: list[dict], column: str) -> list:
    """Collect all non-missing values for *column* across *records*, preserving order.

    Args:
        records: List of record dicts.
        column: Column name to extract.

    Returns:
        Ordered list of non-missing values found in the records.
    """
    return [rec[column] for rec in records if column in rec and not _is_missing(rec[column])]


def _pick_most_complete(values: list) -> object:
    """Return the longest non-null value, measured by its string representation length.

    When *values* is empty (all records are null for this field) ``None`` is returned.

    Args:
        values: Pre-filtered list of non-missing values.

    Returns:
        The value whose string representation is longest, or ``None`` if *values* is empty.
    """
    if not values:
        return None
    return max(values, key=lambda v: len(str(v)))


def _pick_most_frequent(values: list) -> object:
    """Return the most common value, with ties broken by first occurrence.

    Args:
        values: Pre-filtered list of non-missing values.

    Returns:
        The most common value, or ``None`` if *values* is empty.
    """
    if not values:
        return None
    # Counter.most_common() ordering for equal counts is not guaranteed to match insertion
    # order across all Python implementations, so we walk values explicitly.
    counts: Counter = Counter(values)
    max_count = max(counts.values())
    for v in values:
        if counts[v] == max_count:
            return v
    return None  # unreachable, satisfies type checkers


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def generate_golden_record(
    records: list[dict],
    columns: list[str],
    strategy: str = "most_complete",
    primary_source_idx: int | None = None,
) -> dict:
    """Select the best value for each field from a cluster of duplicate records.

    Args:
        records: List of dicts, each representing one record in the cluster.  Keys are
            column names; values are the raw field values (may be ``None`` or
            ``float('nan')`` for missing data).
        columns: Ordered list of column names to include in the returned golden record.
            Columns not present in any record are set to ``None``.
        strategy: Merge strategy controlling how the winning value is chosen per field.
            Must be one of the values defined in :class:`~src.models.MergeStrategy`:
            ``"most_complete"`` (default), ``"most_recent"``, ``"most_frequent"``, or
            ``"primary_source"``.
        primary_source_idx: Index into *records* identifying the primary / trusted source.
            Only relevant when *strategy* is ``"primary_source"``; ignored otherwise.

    Returns:
        A dict with one key per entry in *columns*, holding the selected golden value
        (or ``None`` when every record in the cluster is missing that field).

    Raises:
        ValueError: If *strategy* is not a recognised :class:`~src.models.MergeStrategy`
            value, or if *strategy* is ``"primary_source"`` and *primary_source_idx* is
            ``None`` or out of range.

    Examples:
        >>> recs = [
        ...     {"name": "Jon Smith", "email": None},
        ...     {"name": "John Smith", "email": "john@example.com"},
        ... ]
        >>> generate_golden_record(recs, ["name", "email"], strategy="most_complete")
        {'name': 'John Smith', 'email': 'john@example.com'}
    """
    try:
        resolved_strategy = MergeStrategy(strategy)
    except ValueError:
        valid = ", ".join(f'"{s.value}"' for s in MergeStrategy)
        raise ValueError(f"Unknown merge strategy {strategy!r}. Must be one of: {valid}.")

    if resolved_strategy is MergeStrategy.PRIMARY_SOURCE:
        if primary_source_idx is None:
            raise ValueError(
                "primary_source_idx must be provided when strategy is 'primary_source'."
            )
        if not (0 <= primary_source_idx < len(records)):
            raise ValueError(
                f"primary_source_idx {primary_source_idx} is out of range for a cluster"
                f" with {len(records)} record(s)."
            )

    golden: dict = {}

    for column in columns:
        non_null = _non_null_values(records, column)

        if resolved_strategy is MergeStrategy.MOST_COMPLETE:
            golden[column] = _pick_most_complete(non_null)

        elif resolved_strategy is MergeStrategy.MOST_RECENT:
            # Walk records from last to first; return the first non-missing value found.
            chosen = None
            for rec in reversed(records):
                val = rec.get(column)
                if not _is_missing(val):
                    chosen = val
                    break
            # Fall back to most_complete when the entire column is null in this cluster.
            golden[column] = chosen if chosen is not None else _pick_most_complete(non_null)

        elif resolved_strategy is MergeStrategy.MOST_FREQUENT:
            golden[column] = _pick_most_frequent(non_null)

        else:  # PRIMARY_SOURCE — index validity already checked above
            primary_val = records[primary_source_idx].get(column)  # type: ignore[index]
            if _is_missing(primary_val):
                # Fall back to most_complete for fields absent from the primary record.
                golden[column] = _pick_most_complete(non_null)
            else:
                golden[column] = primary_val

    return golden


def generate_golden_records_for_clusters(
    clusters: list[dict],
    df: pd.DataFrame,
    columns: list[str],
    strategy: str = "most_complete",
) -> list[dict]:
    """Generate a golden record for every cluster in the dataset.

    This is a convenience wrapper around :func:`generate_golden_record` that handles
    extracting per-cluster records from the full DataFrame and assembles the output list.

    Args:
        clusters: List of cluster dicts as produced by
            :func:`~src.resolution.clustering.cluster_matches`.  Each dict must contain
            ``"cluster_label"`` (int) and ``"record_indices"`` (list[int]).
        df: The full dataset DataFrame.  Row positions (``iloc``) must correspond to the
            integer indices stored in ``"record_indices"``.
        columns: Column names to include in each golden record.  Columns absent from *df*
            are silently set to ``None`` in every golden record.
        strategy: Merge strategy forwarded to :func:`generate_golden_record`.  Defaults to
            ``"most_complete"``.  ``"primary_source"`` is not supported at this level
            because there is no per-cluster primary source index available; call
            :func:`generate_golden_record` directly when per-cluster primary sources are
            needed.

    Returns:
        A list of dicts, one per cluster, each containing:
            - ``"cluster_label"`` (int): the cluster's identifier.
            - ``"golden_record"`` (dict): the merged golden record for that cluster.

    Examples:
        >>> import pandas as pd
        >>> df = pd.DataFrame([
        ...     {"name": "Jon Smith",  "city": "Austin"},
        ...     {"name": "John Smith", "city": "Austin"},
        ...     {"name": "Alice Brown","city": "Dallas"},
        ...     {"name": "A. Brown",   "city": "Dallas"},
        ... ])
        >>> clusters = [
        ...     {"cluster_label": 1, "record_indices": [0, 1], "size": 2},
        ...     {"cluster_label": 2, "record_indices": [2, 3], "size": 2},
        ... ]
        >>> results = generate_golden_records_for_clusters(
        ...     clusters, df, ["name", "city"]
        ... )
        >>> results[0]["golden_record"]["name"]
        'John Smith'
        >>> results[1]["golden_record"]["name"]
        'Alice Brown'
    """
    output: list[dict] = []

    for cluster in clusters:
        label: int = cluster["cluster_label"]
        indices: list[int] = cluster["record_indices"]

        # Extract the cluster's rows as a list of plain dicts, skipping any index that
        # falls outside the DataFrame (defensive guard against stale cluster data).
        cluster_records: list[dict] = [
            df.iloc[idx].to_dict() for idx in indices if idx < len(df)
        ]

        golden = generate_golden_record(
            records=cluster_records,
            columns=columns,
            strategy=strategy,
        )

        output.append({"cluster_label": label, "golden_record": golden})

    return output
