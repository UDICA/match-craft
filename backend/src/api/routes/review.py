from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.schemas import LabelBatchRequest
from src.database import get_db
from src.models import (
    CandidatePair,
    LabelDecision,
    LabelingSetEntry,
)
from src.utils.formatting import format_pair_for_review

router = APIRouter(prefix="/datasets", tags=["review"])


@router.get("/{dataset_id}/review")
async def get_review_pairs(
    dataset_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get uncertain pairs for Phase 3 review."""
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
        review_pairs.append(format_pair_for_review(
            pair_id=pair.id,
            record_a_idx=pair.record_a_idx,
            record_b_idx=pair.record_b_idx,
            features=pair.features or {},
            score=pair.model_probability,
            source="model_uncertain",
            phase="review",
        ))

    return {
        "dataset_id": dataset_id,
        "total_uncertain": len(pairs),
        "reviewed": len(reviewed_pair_ids),
        "remaining": len(review_pairs),
        "pairs": review_pairs,
    }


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
        decision = LabelDecision(label.decision.value)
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
