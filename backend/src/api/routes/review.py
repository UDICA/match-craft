import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.schemas import LabelBatchRequest
from src.data.ingestion import read_file
from src.database import get_db
from src.models import (
    CandidatePair,
    Dataset,
    LabelDecision,
    LabelingSetEntry,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/datasets", tags=["review"])

LABEL_TO_DECISION = {
    "match": LabelDecision.SAME,
    "non_match": LabelDecision.DIFFERENT,
    "same": LabelDecision.SAME,
    "different": LabelDecision.DIFFERENT,
    "skip": LabelDecision.SKIP,
}


@router.get("/{dataset_id}/review")
async def get_review_pairs(
    dataset_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get uncertain pairs for Phase 3 review.

    Returns a flat array of pair objects with actual record values,
    matching the frontend PairForReview type.
    """
    # Load dataset and CSV
    ds = await db.get(Dataset, dataset_id)
    if not ds:
        raise HTTPException(404, "Dataset not found")

    df = read_file(Path(ds.filepath))

    # Get pairs classified as "possible" by the model
    stmt = select(CandidatePair).where(
        CandidatePair.dataset_id == dataset_id,
        CandidatePair.model_classification == "possible",
    )
    result = await db.execute(stmt)
    pairs = list(result.scalars().all())

    # Check which already have review entries
    reviewed_pair_ids = set()
    stmt = select(LabelingSetEntry.pair_id).where(
        LabelingSetEntry.dataset_id == dataset_id,
        LabelingSetEntry.is_review.is_(True),
        LabelingSetEntry.decision.isnot(None),
    )
    result = await db.execute(stmt)
    for row in result:
        reviewed_pair_ids.add(row[0])

    review_pairs = []
    for pair in pairs:
        if pair.id in reviewed_pair_ids:
            continue

        record_a = _get_record_values(df, pair.record_a_idx)
        record_b = _get_record_values(df, pair.record_b_idx)

        review_pairs.append({
            "pair_id": pair.id,
            "record_a_idx": pair.record_a_idx,
            "record_b_idx": pair.record_b_idx,
            "record_a": record_a,
            "record_b": record_b,
            "features": pair.features or {},
            "fs_score": pair.fs_score,
            "fs_classification": pair.fs_classification,
            "model_score": pair.model_probability,
            "model_classification": pair.model_classification,
        })

    return review_pairs


@router.post("/{dataset_id}/review")
async def submit_review(
    dataset_id: int,
    batch: LabelBatchRequest,
    db: AsyncSession = Depends(get_db),
):
    """Submit review decisions for uncertain pairs."""
    from src.matching.labeling.store import (
        add_review_entries,
        submit_label,
    )

    # Ensure review entries exist for these pairs
    pair_ids = [entry.pair_id for entry in batch.labels]
    await add_review_entries(db, dataset_id, pair_ids)
    await db.flush()

    # Get the review entries to find their IDs
    stmt = (
        select(LabelingSetEntry)
        .where(
            LabelingSetEntry.dataset_id == dataset_id,
            LabelingSetEntry.pair_id.in_(pair_ids),
            LabelingSetEntry.is_review.is_(True),
        )
    )
    result = await db.execute(stmt)
    entries = {e.pair_id: e for e in result.scalars().all()}

    labeled = 0
    for label in batch.labels:
        entry = entries.get(label.pair_id)
        if not entry:
            continue

        decision = LABEL_TO_DECISION.get(label.label)
        if decision is None:
            continue

        await submit_label(db, entry.id, decision)

        # Update final classification on the pair
        stmt_pair = select(CandidatePair).where(
            CandidatePair.id == label.pair_id,
        )
        r = await db.execute(stmt_pair)
        pair = r.scalar_one_or_none()
        if pair:
            if decision == LabelDecision.SAME:
                pair.final_classification = "match"
            elif decision == LabelDecision.DIFFERENT:
                pair.final_classification = "non_match"
        labeled += 1

    return {"status": "ok", "labeled_count": labeled}


def _get_record_values(df, idx: int) -> dict:
    """Extract a record's values from the DataFrame as a flat dict."""
    if idx < 0 or idx >= len(df):
        return {}
    row = df.iloc[idx]
    return {
        col: (str(val) if val is not None else None)
        for col, val in row.items()
    }
