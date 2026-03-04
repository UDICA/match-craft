import pandas as pd
import pytest

from src.resolution.golden_record import (
    generate_golden_record,
    generate_golden_records_for_clusters,
)


def test_most_complete_strategy():
    """most_complete picks the longest non-null value per field."""
    records = [
        {"name": "Jon", "email": None},
        {"name": "John Smith", "email": "john@example.com"},
    ]
    golden = generate_golden_record(records, ["name", "email"], strategy="most_complete")

    assert golden["name"] == "John Smith"
    assert golden["email"] == "john@example.com"


def test_most_recent_strategy():
    """most_recent picks from the last record with a non-null value."""
    records = [
        {"name": "John Smith", "city": "Austin"},
        {"name": "Jon Smith", "city": "Dallas"},
    ]
    golden = generate_golden_record(records, ["name", "city"], strategy="most_recent")

    assert golden["name"] == "Jon Smith"
    assert golden["city"] == "Dallas"


def test_most_frequent_strategy():
    """most_frequent picks the most common non-null value."""
    records = [
        {"city": "Austin"},
        {"city": "Austin"},
        {"city": "Dallas"},
    ]
    golden = generate_golden_record(records, ["city"], strategy="most_frequent")

    assert golden["city"] == "Austin"


def test_primary_source_strategy():
    """primary_source picks from the designated record."""
    records = [
        {"name": "Jon Smith", "email": "jon@a.com"},
        {"name": "John Smith", "email": "john@b.com"},
    ]
    golden = generate_golden_record(
        records, ["name", "email"],
        strategy="primary_source",
        primary_source_idx=1,
    )

    assert golden["name"] == "John Smith"
    assert golden["email"] == "john@b.com"


def test_primary_source_fallback():
    """primary_source falls back to most_complete when primary value is null."""
    records = [
        {"name": "John Smith", "email": "john@example.com"},
        {"name": None, "email": None},
    ]
    golden = generate_golden_record(
        records, ["name", "email"],
        strategy="primary_source",
        primary_source_idx=1,
    )

    assert golden["name"] == "John Smith"
    assert golden["email"] == "john@example.com"


def test_all_null_returns_none():
    """When all records have null for a field, golden value is None."""
    records = [
        {"name": None},
        {"name": None},
    ]
    golden = generate_golden_record(records, ["name"])
    assert golden["name"] is None


def test_invalid_strategy():
    """Unknown strategy raises ValueError."""
    with pytest.raises(ValueError, match="Unknown"):
        generate_golden_record([{"a": "x"}], ["a"], strategy="invalid")


def test_primary_source_missing_idx():
    """primary_source without idx raises ValueError."""
    with pytest.raises(ValueError, match="primary_source_idx"):
        generate_golden_record(
            [{"a": "x"}], ["a"],
            strategy="primary_source",
        )


def test_generate_for_clusters():
    """generate_golden_records_for_clusters processes all clusters."""
    df = pd.DataFrame([
        {"name": "Jon", "city": "Austin"},
        {"name": "John", "city": "Austin"},
        {"name": "Alice", "city": "Dallas"},
        {"name": "A. Brown", "city": "Dallas"},
    ])
    clusters = [
        {"cluster_label": 1, "record_indices": [0, 1], "size": 2},
        {"cluster_label": 2, "record_indices": [2, 3], "size": 2},
    ]

    results = generate_golden_records_for_clusters(
        clusters, df, ["name", "city"],
    )

    assert len(results) == 2
    assert results[0]["cluster_label"] == 1
    assert results[0]["golden_record"]["city"] == "Austin"
    # "John" is shorter than "A. Brown" but both are cluster-specific
    assert results[0]["golden_record"]["name"] in ("Jon", "John")
