def compute_cross_field_features(
    features: dict[str, float | int | bool | None],
    columns: list[str],
    threshold: float = 0.7,
) -> dict[str, float | int | bool]:
    """Compute aggregate features across all compared fields.

    Args:
        features: All per-column features already computed for a pair.
        columns: List of column names being compared.
        threshold: Similarity threshold for all_fields_above_threshold.
    """
    num_exact = 0
    num_missing = 0
    any_exact = False
    all_above = True
    has_any_score = False

    for col in columns:
        # Check exact match
        exact_key = f"{col}_exact"
        email_exact_key = f"{col}_email_exact"
        addr_exact_key = f"{col}_address_normalized_exact"
        date_exact_key = f"{col}_date_exact"
        phone_exact_key = f"{col}_phone_exact_digits"

        for key in [
            exact_key, email_exact_key, addr_exact_key,
            date_exact_key, phone_exact_key,
        ]:
            if features.get(key) is True:
                num_exact += 1
                any_exact = True
                break

        # Check missing
        missing_key = f"{col}_either_missing"
        if features.get(missing_key) is True:
            num_missing += 1

        # Check if any similarity score is below threshold
        for suffix in [
            "_jaro_winkler", "_levenshtein_norm",
            "_cosine_ngram", "_token_overlap",
            "_phone_digit_overlap", "_email_local_jw",
        ]:
            key = f"{col}{suffix}"
            val = features.get(key)
            if val is not None and isinstance(val, (int, float)):
                has_any_score = True
                if val < threshold:
                    all_above = False

    if not has_any_score:
        all_above = False

    return {
        "num_fields_exact_match": num_exact,
        "num_fields_missing": num_missing,
        "any_field_exact": any_exact,
        "all_fields_above_threshold": all_above,
    }
