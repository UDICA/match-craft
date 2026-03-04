import itertools
from dataclasses import dataclass, field

import jellyfish
import pandas as pd

from src.data.profiler import SemanticType


@dataclass
class BlockingRule:
    columns: list[str]
    method: str  # first_n_chars, exact, phonetic
    params: dict = field(default_factory=dict)


@dataclass
class BlockingStats:
    total_possible_pairs: int
    candidate_pairs: int
    reduction_ratio: float
    rules_used: int
    pairs_per_rule: dict[str, int] = field(default_factory=dict)


def generate_blocking_key(
    record: pd.Series, rule: BlockingRule,
) -> str | None:
    """Generate a blocking key for a record given a rule."""
    parts = []
    for col in rule.columns:
        val = record.get(col)
        if val is None or (isinstance(val, str) and not val.strip()):
            return None  # Can't block on missing values

        val = str(val).strip().lower()

        if rule.method == "first_n_chars":
            n = rule.params.get("n", 3)
            parts.append(val[:n])
        elif rule.method == "exact":
            parts.append(val)
        elif rule.method == "phonetic":
            # Use first word for phonetic blocking
            first_word = val.split()[0] if val.split() else val
            parts.append(jellyfish.soundex(first_word))
        else:
            parts.append(val)

    return "|".join(parts)


def generate_candidate_pairs(
    df: pd.DataFrame,
    rules: list[BlockingRule],
    max_pairs: int = 100_000,
    df2: pd.DataFrame | None = None,
) -> tuple[list[tuple[int, int]], BlockingStats]:
    """Generate candidate pairs using blocking rules.

    For dedup mode (df2 is None): pairs are within df.
    For crossmatch mode (df2 provided): pairs are between df and df2.
    """
    is_crossmatch = df2 is not None
    candidate_set: set[tuple[int, int]] = set()
    pairs_per_rule: dict[str, int] = {}

    if is_crossmatch:
        total_possible = len(df) * len(df2)
    else:
        n = len(df)
        total_possible = n * (n - 1) // 2

    for rule in rules:
        rule_key = f"{rule.method}({','.join(rule.columns)})"
        rule_pairs = 0

        if is_crossmatch:
            rule_pairs = _block_crossmatch(
                df, df2, rule, candidate_set,
            )
        else:
            rule_pairs = _block_dedup(df, rule, candidate_set)

        pairs_per_rule[rule_key] = rule_pairs

        if len(candidate_set) >= max_pairs:
            break

    pairs = sorted(candidate_set)
    if len(pairs) > max_pairs:
        pairs = pairs[:max_pairs]

    reduction = 1 - (len(pairs) / total_possible) if total_possible > 0 else 0

    stats = BlockingStats(
        total_possible_pairs=total_possible,
        candidate_pairs=len(pairs),
        reduction_ratio=round(reduction, 4),
        rules_used=len(rules),
        pairs_per_rule=pairs_per_rule,
    )

    return pairs, stats


def _block_dedup(
    df: pd.DataFrame,
    rule: BlockingRule,
    candidate_set: set[tuple[int, int]],
) -> int:
    """Generate candidate pairs within a single dataset."""
    blocks: dict[str, list[int]] = {}

    for idx in range(len(df)):
        key = generate_blocking_key(df.iloc[idx], rule)
        if key is not None:
            blocks.setdefault(key, []).append(idx)

    count = 0
    for indices in blocks.values():
        if len(indices) < 2:
            continue
        for i, j in itertools.combinations(indices, 2):
            pair = (min(i, j), max(i, j))
            if pair not in candidate_set:
                candidate_set.add(pair)
                count += 1

    return count


def _block_crossmatch(
    df: pd.DataFrame,
    df2: pd.DataFrame,
    rule: BlockingRule,
    candidate_set: set[tuple[int, int]],
) -> int:
    """Generate candidate pairs between two datasets."""
    blocks_a: dict[str, list[int]] = {}
    blocks_b: dict[str, list[int]] = {}

    for idx in range(len(df)):
        key = generate_blocking_key(df.iloc[idx], rule)
        if key is not None:
            blocks_a.setdefault(key, []).append(idx)

    for idx in range(len(df2)):
        key = generate_blocking_key(df2.iloc[idx], rule)
        if key is not None:
            blocks_b.setdefault(key, []).append(idx)

    count = 0
    for key in blocks_a:
        if key not in blocks_b:
            continue
        for i in blocks_a[key]:
            for j in blocks_b[key]:
                pair = (i, j)
                if pair not in candidate_set:
                    candidate_set.add(pair)
                    count += 1

    return count


def suggest_blocking_rules(
    column_types: dict[str, SemanticType],
) -> list[BlockingRule]:
    """Suggest blocking rules based on detected column types."""
    rules = []

    # Group columns by type for rule suggestions
    names = [
        c for c, t in column_types.items()
        if t == SemanticType.PERSON_NAME
    ]
    cities = [
        c for c, t in column_types.items()
        if t == SemanticType.CITY
    ]
    zips = [
        c for c, t in column_types.items()
        if t == SemanticType.POSTAL_CODE
    ]
    phones = [
        c for c, t in column_types.items()
        if t == SemanticType.PHONE
    ]
    emails = [
        c for c, t in column_types.items()
        if t == SemanticType.EMAIL
    ]

    # Rule 1: First 3 chars of last name (or first name) + city
    if names and cities:
        rules.append(BlockingRule(
            columns=[names[0], cities[0]],
            method="first_n_chars",
            params={"n": 3},
        ))

    # Rule 2: Same ZIP prefix
    if zips:
        rules.append(BlockingRule(
            columns=[zips[0]],
            method="first_n_chars",
            params={"n": 3},
        ))

    # Rule 3: Same phone prefix
    if phones:
        rules.append(BlockingRule(
            columns=[phones[0]],
            method="first_n_chars",
            params={"n": 7},
        ))

    # Rule 4: Same email domain
    if emails:
        rules.append(BlockingRule(
            columns=[emails[0]],
            method="exact",
        ))

    # Rule 5: Phonetic blocking on names
    if names and len(names) >= 2:
        rules.append(BlockingRule(
            columns=[names[-1]],  # last name
            method="phonetic",
        ))
    elif names:
        rules.append(BlockingRule(
            columns=[names[0]],
            method="phonetic",
        ))

    # Fallback: if no rules generated, use first_n_chars on first column
    if not rules:
        first_col = list(column_types.keys())[0]
        rules.append(BlockingRule(
            columns=[first_col],
            method="first_n_chars",
            params={"n": 3},
        ))

    return rules
