from src.api.schemas import (
    FieldComparison,
    PairForReview,
    RecordData,
)


def format_pair_for_review(
    pair_id: int,
    record_a_idx: int,
    record_b_idx: int,
    features: dict,
    score: float | None = None,
    source: str | None = None,
    phase: str = "labeling",
    record_a_values: dict | None = None,
    record_b_values: dict | None = None,
) -> PairForReview:
    """Format a candidate pair for the review UI."""
    # Extract field comparisons from features
    field_comparisons = _extract_field_comparisons(features)

    return PairForReview(
        pair_id=pair_id,
        record_a=RecordData(
            index=record_a_idx,
            values=record_a_values or {},
        ),
        record_b=RecordData(
            index=record_b_idx,
            values=record_b_values or {},
        ),
        field_comparisons=field_comparisons,
        overall_score=score,
        source=source,
        phase=phase,
    )


def _extract_field_comparisons(
    features: dict,
) -> list[FieldComparison]:
    """Group features by column and build field comparisons."""
    # Collect unique column prefixes from feature keys
    columns: dict[str, dict] = {}
    skip_keys = {
        "num_fields_exact_match",
        "num_fields_missing",
        "any_field_exact",
        "all_fields_above_threshold",
    }

    for key, value in features.items():
        if key in skip_keys:
            continue

        # Find the column name by splitting off the last suffix
        parts = key.rsplit("_", 1)
        if len(parts) == 2:
            # Try common suffixes to identify the column
            col = _extract_column_name(key)
            if col not in columns:
                columns[col] = {}
            columns[col][key] = value

    comparisons = []
    for col, feat_dict in columns.items():
        # Determine similarity level from the features
        level = _similarity_level(feat_dict, col)
        missing_key = f"{col}_either_missing"
        is_missing = feat_dict.get(missing_key, False)
        if is_missing:
            level = "missing"

        comparisons.append(FieldComparison(
            column=col,
            value_a=None,
            value_b=None,
            features=feat_dict,
            similarity_level=level,
        ))

    return comparisons


def _extract_column_name(feature_key: str) -> str:
    """Extract column name from a feature key like 'first_name_jaro_winkler'."""
    known_suffixes = [
        "_jaro_winkler", "_levenshtein_norm", "_exact",
        "_contains", "_startswith", "_length_diff",
        "_cosine_ngram", "_token_overlap", "_either_missing",
        "_soundex_match", "_metaphone_match",
        "_email_exact", "_email_domain_match", "_email_local_jw",
        "_phone_exact_digits", "_phone_digit_overlap",
        "_phone_transposed",
        "_address_normalized_exact",
        "_date_exact", "_date_diff_days",
        "_date_within_tolerance",
        "_abs_diff", "_rel_diff",
    ]
    for suffix in sorted(known_suffixes, key=len, reverse=True):
        if feature_key.endswith(suffix):
            return feature_key[: -len(suffix)]
    return feature_key


def _similarity_level(
    features: dict, column: str,
) -> str:
    """Determine similarity level from feature values."""
    # Check primary similarity score
    for suffix in [
        "_jaro_winkler", "_levenshtein_norm",
        "_cosine_ngram", "_token_overlap",
        "_email_local_jw", "_phone_digit_overlap",
    ]:
        key = f"{column}{suffix}"
        val = features.get(key)
        if val is not None and isinstance(val, (int, float)):
            if val >= 0.85:
                return "high"
            if val >= 0.5:
                return "medium"
            return "low"

    # Check exact match features
    for suffix in [
        "_exact", "_email_exact",
        "_address_normalized_exact",
        "_date_exact", "_phone_exact_digits",
    ]:
        key = f"{column}{suffix}"
        val = features.get(key)
        if val is True:
            return "high"
        if val is False:
            return "low"

    return "medium"


def format_score_distribution(
    scores, n_bins: int = 20,
) -> list[dict]:
    """Create histogram bins from a list of scores."""
    import numpy as np

    if len(scores) == 0:
        return []

    scores = np.array(scores)
    min_score = float(np.min(scores))
    max_score = float(np.max(scores))

    if min_score == max_score:
        return [
            {"bin_start": min_score, "bin_end": max_score, "count": len(scores)},
        ]

    bin_edges = np.linspace(min_score, max_score, n_bins + 1)
    counts, _ = np.histogram(scores, bins=bin_edges)

    return [
        {
            "bin_start": round(float(bin_edges[i]), 4),
            "bin_end": round(float(bin_edges[i + 1]), 4),
            "count": int(counts[i]),
        }
        for i in range(len(counts))
    ]
