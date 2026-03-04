"""Match report export: one CSV row per candidate pair with all features."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

# Scalar columns that always appear before the flattened feature columns.
_LEADING_COLUMNS = [
    "pair_id",
    "record_a_idx",
    "record_b_idx",
    "fs_score",
    "fs_classification",
    "model_probability",
    "model_classification",
    "final_classification",
]


def export_match_report(pairs_data: list[dict], output_path: Path) -> Path:
    """Write a CSV match report with one row per candidate pair.

    Every comparison feature is flattened into its own column. Scalar pair
    metadata (indices, scores, classifications) appears in fixed leading
    columns; feature columns follow in the order they are encountered across
    all pairs.

    Missing feature values for a pair are filled with ``None`` / NaN so that
    the CSV is rectangular regardless of whether different pairs have
    different feature sets.

    Args:
        pairs_data: List of dicts, one per candidate pair. Expected keys:

            - ``pair_id`` (str | int): unique pair identifier.
            - ``record_a_idx`` (int): row index of the first record in the
              source DataFrame.
            - ``record_b_idx`` (int): row index of the second record.
            - ``features`` (dict[str, float | bool | int | None]): mapping
              of feature name to computed value.
            - ``fs_score`` (float | None): Fellegi-Sunter composite score.
            - ``fs_classification`` (str | None): FS initial classification
              (e.g. ``"match"``, ``"uncertain"``, ``"non_match"``).
            - ``model_probability`` (float | None): LightGBM predicted
              probability of a match.  ``None`` before Phase 2 runs.
            - ``model_classification`` (str | None): threshold-based label
              from the supervised model.
            - ``final_classification`` (str | None): definitive label after
              human review reconciliation.

        output_path: Destination file path (will be created; parents must
            exist or will be created automatically).

    Returns:
        Resolved *output_path* where the CSV was written.

    Raises:
        OSError: If the destination cannot be written.
    """
    dest = Path(output_path)
    dest.parent.mkdir(parents=True, exist_ok=True)

    if not pairs_data:
        # Write an empty CSV with the standard leading headers.
        empty_df = pd.DataFrame(columns=_LEADING_COLUMNS)
        empty_df.to_csv(dest, index=False)
        return dest

    rows: list[dict] = []
    for pair in pairs_data:
        features: dict = pair.get("features") or {}
        row: dict = {col: pair.get(col) for col in _LEADING_COLUMNS}
        # Flatten features: prefix "feat_" is NOT added — column names are
        # taken verbatim so they match the names used during training.
        row.update(features)
        rows.append(row)

    df = pd.DataFrame(rows)

    # Guarantee that all leading columns appear first in the defined order,
    # followed by feature columns in stable alphabetical order.
    leading_present = [c for c in _LEADING_COLUMNS if c in df.columns]
    feature_cols = sorted(c for c in df.columns if c not in _LEADING_COLUMNS)
    df = df[leading_present + feature_cols]

    df.to_csv(dest, index=False)
    return dest
