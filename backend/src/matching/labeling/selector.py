"""Smart labeling set selection for the human-in-the-loop review step.

The labeling set is curated to give the supervised model the best possible
training signal: clear matches and clear non-matches anchor the model at both
ends, while uncertain pairs teach it to discriminate in the hard middle zone.
A model trained only on borderline cases cannot generalise; one trained only on
easy cases will never learn where the decision boundary lives.
"""

from __future__ import annotations

import logging
from typing import Literal

import numpy as np

logger = logging.getLogger(__name__)

# Source labels returned in each selection dict
Source = Literal["high_confidence_match", "high_confidence_non_match", "uncertain"]

# Desired proportions when all buckets have enough items
_MATCH_FRAC = 0.30
_NON_MATCH_FRAC = 0.30
_UNCERTAIN_FRAC = 0.40


def select_labeling_set(
    classifications: list[str],
    scores: np.ndarray,
    total_size: int = 45,
) -> list[dict]:
    """Select a stratified labeling set from Fellegi-Sunter classified pairs.

    Draws roughly 30 % from high-confidence matches (highest scores first),
    30 % from high-confidence non-matches (lowest scores first), and 40 % from
    uncertain pairs spread evenly across their score range.  When a bucket
    contains fewer items than its quota the shortfall is redistributed
    proportionally to the other two buckets.

    Args:
        classifications: Per-pair classification strings, one of
            ``"match"``, ``"non_match"``, or ``"uncertain"``.
        scores: Fellegi-Sunter composite score for each pair, aligned with
            ``classifications``.
        total_size: Target number of pairs to select.  Capped at
            ``len(classifications)`` when the total pool is smaller.

    Returns:
        A list of dicts ``{"pair_index": int, "source": str}``, where
        *pair_index* is the original index into *classifications* / *scores*
        and *source* is one of ``"high_confidence_match"``,
        ``"high_confidence_non_match"``, or ``"uncertain"``.
    """
    n_pairs = len(classifications)

    if n_pairs == 0:
        logger.warning("select_labeling_set called with an empty classification list")
        return []

    # Cap total_size at the available pool
    total_size = min(total_size, n_pairs)

    # ------------------------------------------------------------------ #
    # Partition indices by bucket                                          #
    # ------------------------------------------------------------------ #
    match_idx: list[int] = []
    non_match_idx: list[int] = []
    uncertain_idx: list[int] = []

    for i, cls in enumerate(classifications):
        if cls == "match":
            match_idx.append(i)
        elif cls == "non_match":
            non_match_idx.append(i)
        else:
            uncertain_idx.append(i)

    # ------------------------------------------------------------------ #
    # Compute per-bucket quotas, then redistribute any shortfalls          #
    # ------------------------------------------------------------------ #
    quotas = _compute_quotas(
        total_size=total_size,
        n_match=len(match_idx),
        n_non_match=len(non_match_idx),
        n_uncertain=len(uncertain_idx),
    )

    n_match_want = quotas["match"]
    n_non_match_want = quotas["non_match"]
    n_uncertain_want = quotas["uncertain"]

    # ------------------------------------------------------------------ #
    # Select from each bucket                                              #
    # ------------------------------------------------------------------ #
    selected: list[dict] = []

    # Matches: highest scores first (most certain positives)
    sorted_match = sorted(match_idx, key=lambda i: scores[i], reverse=True)
    for idx in sorted_match[:n_match_want]:
        selected.append({"pair_index": idx, "source": "high_confidence_match"})

    # Non-matches: lowest scores first (most certain negatives)
    sorted_non_match = sorted(non_match_idx, key=lambda i: scores[i])
    for idx in sorted_non_match[:n_non_match_want]:
        selected.append({"pair_index": idx, "source": "high_confidence_non_match"})

    # Uncertain: spread evenly across the score range so the model sees the
    # full distribution of borderline cases, not just a cluster near the mean.
    selected_uncertain = _sample_evenly(uncertain_idx, scores, n_uncertain_want)
    for idx in selected_uncertain:
        selected.append({"pair_index": idx, "source": "uncertain"})

    logger.info(
        "Labeling set selected: %d high-confidence matches, "
        "%d high-confidence non-matches, %d uncertain (total %d of %d pairs)",
        n_match_want,
        n_non_match_want,
        len(selected_uncertain),
        len(selected),
        n_pairs,
    )

    return selected


# --------------------------------------------------------------------------- #
# Internal helpers                                                             #
# --------------------------------------------------------------------------- #


def _compute_quotas(
    total_size: int,
    n_match: int,
    n_non_match: int,
    n_uncertain: int,
) -> dict[str, int]:
    """Compute per-bucket quotas, redistributing any shortfalls.

    Desired fractions are 30/30/40.  If a bucket has fewer items than its
    ideal quota the shortfall is redistributed proportionally to the remaining
    two buckets (iteratively, in case the second redistribution also hits a
    cap).

    Args:
        total_size: Total number of pairs to select.
        n_match: Available matches.
        n_non_match: Available non-matches.
        n_uncertain: Available uncertain pairs.

    Returns:
        Dict with keys ``"match"``, ``"non_match"``, ``"uncertain"`` holding
        the final integer quotas.
    """
    ideal = {
        "match": round(total_size * _MATCH_FRAC),
        "non_match": round(total_size * _NON_MATCH_FRAC),
        "uncertain": round(total_size * _UNCERTAIN_FRAC),
    }

    # Correct for rounding so quotas sum exactly to total_size
    diff = total_size - sum(ideal.values())
    if diff != 0:
        # Apply the rounding correction to the largest bucket
        largest = max(ideal, key=lambda k: ideal[k])
        ideal[largest] += diff

    available = {"match": n_match, "non_match": n_non_match, "uncertain": n_uncertain}

    # Iteratively cap and redistribute until stable
    for _ in range(3):  # at most 3 iterations; converges quickly
        overflow = 0
        needs_redistribution: list[str] = []
        for bucket in ("match", "non_match", "uncertain"):
            if ideal[bucket] > available[bucket]:
                overflow += ideal[bucket] - available[bucket]
                ideal[bucket] = available[bucket]
            else:
                needs_redistribution.append(bucket)

        if overflow == 0 or not needs_redistribution:
            break

        # Distribute overflow proportionally among uncapped buckets
        remaining_capacity = sum(
            available[b] - ideal[b] for b in needs_redistribution
        )
        if remaining_capacity <= 0:
            break

        distributed = 0
        for b in needs_redistribution[:-1]:
            cap = available[b] - ideal[b]
            share = round(overflow * cap / remaining_capacity)
            share = min(share, cap)
            ideal[b] += share
            distributed += share

        # Give any leftover to the last uncapped bucket
        last = needs_redistribution[-1]
        remaining = min(overflow - distributed, available[last] - ideal[last])
        ideal[last] += remaining

    return ideal


def _sample_evenly(
    indices: list[int],
    scores: np.ndarray,
    n_want: int,
) -> list[int]:
    """Select *n_want* indices spread as uniformly as possible across the score
    range of *indices*.

    Sorts the candidates by score and picks every k-th element so the sample
    covers the full range rather than clustering near the middle.

    Args:
        indices: Candidate pair indices (from the uncertain bucket).
        scores: Full score array (indexed by pair index).
        n_want: How many to select.

    Returns:
        Selected pair indices.
    """
    if not indices or n_want <= 0:
        return []

    n_want = min(n_want, len(indices))

    sorted_by_score = sorted(indices, key=lambda i: scores[i])

    if n_want == len(sorted_by_score):
        return sorted_by_score

    # Pick positions spread evenly from 0 to len-1
    if n_want == 1:
        positions = [len(sorted_by_score) // 2]
    else:
        positions = [
            round(i * (len(sorted_by_score) - 1) / (n_want - 1))
            for i in range(n_want)
        ]

    seen: set[int] = set()
    result: list[int] = []
    for pos in positions:
        idx = sorted_by_score[pos]
        if idx not in seen:
            result.append(idx)
            seen.add(idx)

    return result
