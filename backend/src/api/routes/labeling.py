from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.api.schemas import (
    LabelBatchRequest,
    LabelingSetResponse,
    PairForReview,
)
from src.database import get_db
from src.models import (
    Dataset,
    LabelDecision,
    LabelingSetEntry,
)
from src.utils.formatting import format_pair_for_review

router = APIRouter(prefix="/datasets", tags=["labeling"])


@router.get("/{dataset_id}/labeling-set")
async def get_labeling_set(
    dataset_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get the curated labeling set for review."""
    stmt = (
        select(LabelingSetEntry)
        .options(selectinload(LabelingSetEntry.pair))
        .where(
            LabelingSetEntry.dataset_id == dataset_id,
            LabelingSetEntry.is_review.is_(False),
        )
    )
    result = await db.execute(stmt)
    entries = list(result.scalars().all())

    if not entries:
        raise HTTPException(
            404, "No labeling set found. Run Phase 1 first.",
        )

    # Load dataset to check status
    ds = await db.get(Dataset, dataset_id)
    if not ds:
        raise HTTPException(404, "Dataset not found")

    # Build review pairs
    pairs = []
    labeled_count = 0
    for entry in entries:
        if entry.decision is not None:
            labeled_count += 1
        pair_data = await _build_pair_review(
            db, entry, dataset_id, "labeling",
        )
        if pair_data:
            pairs.append(pair_data)

    return LabelingSetResponse(
        dataset_id=dataset_id,
        total_pairs=len(entries),
        labeled_count=labeled_count,
        unlabeled_count=len(entries) - labeled_count,
        pairs=pairs,
    )


@router.post("/{dataset_id}/labels")
async def submit_labels(
    dataset_id: int,
    batch: LabelBatchRequest,
    db: AsyncSession = Depends(get_db),
):
    """Submit labels for reviewed pairs."""

    from src.matching.labeling.store import submit_label

    labeled_count = 0
    for label in batch.labels:
        try:
            decision = LabelDecision(label.decision.value)
            await submit_label(db, label.pair_id, decision)
            labeled_count += 1
        except Exception as e:
            raise HTTPException(
                400, f"Error labeling pair {label.pair_id}: {e}",
            ) from e

    return {
        "status": "ok",
        "labeled_count": labeled_count,
    }


async def _build_pair_review(
    db: AsyncSession,
    entry: LabelingSetEntry,
    dataset_id: int,
    phase: str,
) -> PairForReview | None:
    """Build a PairForReview from a labeling entry."""
    pair = entry.pair
    if not pair:
        return None

    return format_pair_for_review(
        pair_id=pair.id,
        record_a_idx=pair.record_a_idx,
        record_b_idx=pair.record_b_idx,
        features=pair.features or {},
        score=pair.fs_score or pair.model_probability,
        source=entry.source.value if entry.source else None,
        phase=phase,
    )
