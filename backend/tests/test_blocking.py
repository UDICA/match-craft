import pandas as pd

from src.data.profiler import SemanticType
from src.matching.blocking import (
    BlockingRule,
    generate_candidate_pairs,
    suggest_blocking_rules,
)


def _make_df():
    return pd.DataFrame({
        "first_name": [
            "John", "Jon", "Jane", "Bob", "Robert",
        ],
        "last_name": [
            "Smith", "Smyth", "Doe", "Johnson", "Smith",
        ],
        "city": [
            "New York", "New York", "Boston", "Chicago", "New York",
        ],
        "email": [
            "john@test.com", "jon@test.com",
            "jane@other.com", "bob@test.com", "rob@test.com",
        ],
    })


def test_first_n_chars_blocking():
    df = _make_df()
    rules = [
        BlockingRule(
            columns=["last_name"],
            method="first_n_chars",
            params={"n": 2},
        ),
    ]
    pairs, stats = generate_candidate_pairs(df, rules)
    # Smith, Smyth → both start with "sm"
    assert len(pairs) > 0
    assert stats.candidate_pairs < stats.total_possible_pairs


def test_exact_blocking():
    df = _make_df()
    rules = [
        BlockingRule(columns=["city"], method="exact"),
    ]
    pairs, stats = generate_candidate_pairs(df, rules)
    # 3 records in New York → 3 pairs
    assert len(pairs) == 3


def test_phonetic_blocking():
    df = _make_df()
    rules = [
        BlockingRule(columns=["last_name"], method="phonetic"),
    ]
    pairs, stats = generate_candidate_pairs(df, rules)
    # Smith and Smyth have same soundex
    assert any(
        (0, 1) == p or (1, 0) == p for p in pairs
    )


def test_multiple_rules_union():
    df = _make_df()
    rules = [
        BlockingRule(
            columns=["last_name"],
            method="first_n_chars",
            params={"n": 2},
        ),
        BlockingRule(columns=["city"], method="exact"),
    ]
    pairs, stats = generate_candidate_pairs(df, rules)
    # Union of both rules
    assert stats.rules_used == 2
    assert len(pairs) > 0


def test_crossmatch_blocking():
    df1 = pd.DataFrame({
        "name": ["John", "Jane"],
        "city": ["NYC", "Boston"],
    })
    df2 = pd.DataFrame({
        "name": ["Jon", "Bob"],
        "city": ["NYC", "Chicago"],
    })
    rules = [
        BlockingRule(columns=["city"], method="exact"),
    ]
    pairs, stats = generate_candidate_pairs(
        df1, rules, df2=df2,
    )
    # Only John (NYC) pairs with Jon (NYC)
    assert (0, 0) in pairs
    assert stats.total_possible_pairs == 4  # 2 * 2


def test_max_pairs_limit():
    df = _make_df()
    rules = [
        BlockingRule(columns=["city"], method="exact"),
    ]
    pairs, stats = generate_candidate_pairs(
        df, rules, max_pairs=2,
    )
    assert len(pairs) <= 2


def test_suggest_blocking_rules():
    col_types = {
        "first_name": SemanticType.PERSON_NAME,
        "last_name": SemanticType.PERSON_NAME,
        "email": SemanticType.EMAIL,
        "city": SemanticType.CITY,
        "zip": SemanticType.POSTAL_CODE,
    }
    rules = suggest_blocking_rules(col_types)
    assert len(rules) >= 2
    methods = {r.method for r in rules}
    assert len(methods) > 0


def test_empty_blocking():
    """No pairs generated when all values are null."""
    df = pd.DataFrame({
        "name": [None, None, None],
    })
    rules = [
        BlockingRule(columns=["name"], method="exact"),
    ]
    pairs, stats = generate_candidate_pairs(df, rules)
    assert len(pairs) == 0
