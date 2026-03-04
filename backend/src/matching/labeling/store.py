"""Durable label storage and retrieval.

Label decisions must survive a page refresh — they are persisted in the
application database (SQLite or PostgreSQL) so that review progress is never
lost mid-session.  All operations are async to keep the FastAPI event loop
unblocked during write-heavy review bursts.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import LabelDecision, LabelingSetEntry, LabelingSource

logger = logging.getLogger(__name__)


async def create_labeling_set(
    db: AsyncSession,
    dataset_id: int,
    selections: list[dict],
    pair_id_map: dict[int, int],
) -> int:
    """Persist the initial labeling set entries produced by the selector.

    Each entry links a ``CandidatePair`` to the dataset and records *why* that
    pair was chosen (high-confidence match, high-confidence non-match, or
    uncertain) so the review UI can surface the right context.

    Args:
        db: Active async database session.
        dataset_id: ID of the owning dataset.
        selections: Output of :func:`selector.select_labeling_set` — a list of
            dicts with keys ``"pair_index"`` and ``"source"``.
        pair_id_map: Mapping from ``pair_index`` (position in the candidate
            pair array) to ``CandidatePair.id`` in the database.

    Returns:
        Number of ``LabelingSetEntry`` rows created.
    """
    entries: list[LabelingSetEntry] = []

    for sel in selections:
        pair_index: int = sel["pair_index"]
        source_str: str = sel["source"]

        pair_db_id = pair_id_map.get(pair_index)
        if pair_db_id is None:
            logger.warning(
                "pair_index %d not found in pair_id_map for dataset %d — skipping",
                pair_index,
                dataset_id,
            )
            continue

        try:
            source = LabelingSource(source_str)
        except ValueError:
            logger.warning(
                "Unknown labeling source %r for pair_index %d — skipping",
                source_str,
                pair_index,
            )
            continue

        entries.append(
            LabelingSetEntry(
                dataset_id=dataset_id,
                pair_id=pair_db_id,
                source=source,
                decision=None,
                labeled_at=None,
                is_review=False,
            )
        )

    if entries:
        db.add_all(entries)
        await db.flush()

    logger.info(
        "Created %d labeling set entries for dataset %d",
        len(entries),
        dataset_id,
    )
    return len(entries)


async def submit_label(
    db: AsyncSession,
    entry_id: int,
    decision: LabelDecision,
) -> None:
    """Record a user's label decision for a single labeling set entry.

    The timestamp is always set to *now* so the audit trail captures when
    each label was made.  Calling this on an already-labeled entry overwrites
    the previous decision — the reviewer may change their mind.

    Args:
        db: Active async database session.
        entry_id: Primary key of the ``LabelingSetEntry`` to update.
        decision: The reviewer's decision (``SAME``, ``DIFFERENT``, or
            ``SKIP``).

    Raises:
        ValueError: If no entry with *entry_id* exists.
    """
    result = await db.get(LabelingSetEntry, entry_id)
    if result is None:
        raise ValueError(f"LabelingSetEntry id={entry_id} not found")

    result.decision = decision
    result.labeled_at = datetime.now(UTC)
    await db.flush()

    logger.debug(
        "Recorded decision=%s for labeling entry id=%d", decision.value, entry_id
    )


async def get_labeling_set(
    db: AsyncSession,
    dataset_id: int,
    include_labeled: bool = True,
) -> list[LabelingSetEntry]:
    """Fetch labeling set entries for a dataset.

    Args:
        db: Active async database session.
        dataset_id: ID of the dataset whose entries to retrieve.
        include_labeled: When ``True`` (default), all entries are returned.
            When ``False``, only entries where *decision* is ``None`` are
            returned (i.e. not yet acted on).

    Returns:
        Ordered list of ``LabelingSetEntry`` objects (ordered by primary key
        for stable pagination in the review UI).
    """
    stmt = (
        select(LabelingSetEntry)
        .where(LabelingSetEntry.dataset_id == dataset_id)
        .order_by(LabelingSetEntry.id)
    )

    if not include_labeled:
        stmt = stmt.where(LabelingSetEntry.decision.is_(None))

    rows = await db.execute(stmt)
    return list(rows.scalars().all())


async def get_labeled_pairs(
    db: AsyncSession,
    dataset_id: int,
) -> list[LabelingSetEntry]:
    """Return only entries that have a definitive label (SAME or DIFFERENT).

    SKIP decisions are excluded because a skipped pair has no training signal
    — the reviewer explicitly declined to commit to either class.

    Args:
        db: Active async database session.
        dataset_id: ID of the target dataset.

    Returns:
        List of ``LabelingSetEntry`` objects with a non-null, non-SKIP
        decision, ordered by primary key.
    """
    stmt = (
        select(LabelingSetEntry)
        .where(LabelingSetEntry.dataset_id == dataset_id)
        .where(LabelingSetEntry.decision.is_not(None))
        .where(LabelingSetEntry.decision != LabelDecision.SKIP)
        .order_by(LabelingSetEntry.id)
    )

    rows = await db.execute(stmt)
    return list(rows.scalars().all())


async def get_unlabeled_count(
    db: AsyncSession,
    dataset_id: int,
) -> int:
    """Count entries that have not yet been acted on (decision is NULL).

    Used by the review UI to show progress ("Labeled 12 of 45 pairs").

    Args:
        db: Active async database session.
        dataset_id: ID of the target dataset.

    Returns:
        Integer count of entries with ``decision IS NULL``.
    """
    stmt = (
        select(func.count())
        .select_from(LabelingSetEntry)
        .where(LabelingSetEntry.dataset_id == dataset_id)
        .where(LabelingSetEntry.decision.is_(None))
    )

    result = await db.execute(stmt)
    return result.scalar_one()


async def add_review_entries(
    db: AsyncSession,
    dataset_id: int,
    pair_ids: list[int],
) -> int:
    """Enqueue Phase 3 uncertain pairs for human review.

    These entries are flagged with ``is_review=True`` to distinguish them from
    the Phase 1 initial labeling set.  Their source is set to
    ``UNCERTAIN`` — the model identified them as needing human arbitration.

    Pairs that already have a review entry for this dataset are silently
    skipped to avoid creating duplicate review tasks if this function is called
    more than once (e.g. after each retrain).

    Args:
        db: Active async database session.
        dataset_id: ID of the owning dataset.
        pair_ids: List of ``CandidatePair.id`` values to enqueue.

    Returns:
        Number of new review entries created.
    """
    if not pair_ids:
        return 0

    # Find which pair_ids already have an is_review entry so we skip them
    existing_stmt = (
        select(LabelingSetEntry.pair_id)
        .where(LabelingSetEntry.dataset_id == dataset_id)
        .where(LabelingSetEntry.is_review.is_(True))
    )
    existing_result = await db.execute(existing_stmt)
    already_queued: set[int] = {row for row in existing_result.scalars()}

    new_entries: list[LabelingSetEntry] = []
    for pair_db_id in pair_ids:
        if pair_db_id in already_queued:
            continue
        new_entries.append(
            LabelingSetEntry(
                dataset_id=dataset_id,
                pair_id=pair_db_id,
                source=LabelingSource.UNCERTAIN,
                decision=None,
                labeled_at=None,
                is_review=True,
            )
        )

    if new_entries:
        db.add_all(new_entries)
        await db.flush()

    logger.info(
        "Added %d Phase 3 review entries for dataset %d (%d already queued)",
        len(new_entries),
        dataset_id,
        len(already_queued),
    )
    return len(new_entries)
