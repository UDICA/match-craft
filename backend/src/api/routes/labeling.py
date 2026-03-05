import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.api.schemas import LabelBatchRequest
from src.data.ingestion import read_file
from src.database import get_db
from src.models import (
    Dataset,
    LabelDecision,
    LabelingSetEntry,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/datasets", tags=["labeling"])

# Maps frontend label values to internal decision enum.
LABEL_TO_DECISION = {
    "match": LabelDecision.SAME,
    "non_match": LabelDecision.DIFFERENT,
    "same": LabelDecision.SAME,
    "different": LabelDecision.DIFFERENT,
    "skip": LabelDecision.SKIP,
}


@router.get("/{dataset_id}/labeling-set")
async def get_labeling_set(
    dataset_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get the curated labeling set for review.

    Returns a flat array of pair objects with actual record values loaded
    from the dataset CSV, matching the frontend PairForReview type.
    """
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

    # Load dataset and CSV
    ds = await db.get(Dataset, dataset_id)
    if not ds:
        raise HTTPException(404, "Dataset not found")

    df = read_file(Path(ds.filepath))

    # Build flat pairs matching frontend PairForReview type
    pairs = []
    for entry in entries:
        pair = entry.pair
        if not pair:
            continue

        # Skip already-labeled pairs (only show unlabeled)
        if entry.decision is not None:
            continue

        record_a = _get_record_values(df, pair.record_a_idx)
        record_b = _get_record_values(df, pair.record_b_idx)

        pairs.append({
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

    return pairs


@router.post("/{dataset_id}/labels")
async def submit_labels(
    dataset_id: int,
    batch: LabelBatchRequest,
    db: AsyncSession = Depends(get_db),
):
    """Submit labels for reviewed pairs.

    Accepts the frontend format: {labels: [{pair_id, label: "match"/"non_match"}]}.
    Maps pair_id to the corresponding LabelingSetEntry before recording the decision.
    """
    from src.matching.labeling.store import submit_label

    # Look up all labeling entries for this dataset, keyed by pair_id
    stmt = (
        select(LabelingSetEntry)
        .where(LabelingSetEntry.dataset_id == dataset_id)
    )
    result = await db.execute(stmt)
    entry_by_pair_id = {e.pair_id: e for e in result.scalars().all()}

    labeled_count = 0
    for label in batch.labels:
        decision = LABEL_TO_DECISION.get(label.label)
        if decision is None:
            raise HTTPException(
                400,
                f"Invalid label value: {label.label!r}. "
                f"Expected: match, non_match, or skip.",
            )

        entry = entry_by_pair_id.get(label.pair_id)
        if not entry:
            logger.warning(
                "No labeling entry found for pair_id=%d in dataset %d",
                label.pair_id, dataset_id,
            )
            continue

        try:
            await submit_label(db, entry.id, decision)
            labeled_count += 1
        except Exception as e:
            raise HTTPException(
                400, f"Error labeling pair {label.pair_id}: {e}",
            ) from e

    return {
        "status": "ok",
        "labeled_count": labeled_count,
    }


def _get_record_values(df, idx: int) -> dict:
    """Extract a record's values from the DataFrame as a flat dict."""
    if idx < 0 or idx >= len(df):
        return {}
    row = df.iloc[idx]
    return {
        col: (str(val) if val is not None else None)
        for col, val in row.items()
    }
