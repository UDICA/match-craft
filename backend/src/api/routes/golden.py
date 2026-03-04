from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.schemas import (
    ClusterResponse,
    GoldenRecordResponse,
    GoldenRecordUpdate,
)
from src.data.ingestion import read_file
from src.database import get_db
from src.models import CandidatePair, Cluster, Dataset
from src.resolution.clustering import cluster_matches
from src.resolution.conflict_detection import detect_conflicts
from src.resolution.golden_record import generate_golden_record

router = APIRouter(prefix="/datasets", tags=["golden"])


@router.get("/{dataset_id}/clusters")
async def get_clusters(
    dataset_id: int,
    db: AsyncSession = Depends(get_db),
):
    """List duplicate clusters for a dataset."""
    # Check for persisted clusters first
    stmt = select(Cluster).where(Cluster.dataset_id == dataset_id)
    result = await db.execute(stmt)
    existing = list(result.scalars().all())

    if existing:
        return [
            ClusterResponse(
                cluster_id=c.id,
                cluster_label=c.cluster_label,
                size=c.size,
                has_conflict=c.has_conflict,
                conflict_details=c.conflict_details,
            )
            for c in existing
        ]

    # Generate clusters on the fly from candidate pairs
    dataset = await db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(404, "Dataset not found")

    stmt = select(CandidatePair).where(
        CandidatePair.dataset_id == dataset_id,
    )
    result = await db.execute(stmt)
    pairs = list(result.scalars().all())

    if not pairs:
        raise HTTPException(404, "No candidate pairs found. Run matching first.")

    pair_tuples = [
        (p.record_a_idx, p.record_b_idx, p.final_classification or "non_match")
        for p in pairs
    ]

    clusters = cluster_matches(pair_tuples)
    conflict_results = detect_conflicts(pair_tuples, clusters)
    conflict_map = {
        cr["cluster_label"]: cr for cr in conflict_results
    }

    # Persist clusters
    for cl in clusters:
        conflict_info = conflict_map.get(cl["cluster_label"], {})
        cluster_obj = Cluster(
            dataset_id=dataset_id,
            cluster_label=cl["cluster_label"],
            record_indices=cl["record_indices"],
            size=cl["size"],
            has_conflict=conflict_info.get("has_conflict", False),
            conflict_details=conflict_info.get("conflict_details"),
        )
        db.add(cluster_obj)

    await db.flush()

    # Re-query to get IDs
    stmt = select(Cluster).where(Cluster.dataset_id == dataset_id)
    result = await db.execute(stmt)
    saved = list(result.scalars().all())

    return [
        ClusterResponse(
            cluster_id=c.id,
            cluster_label=c.cluster_label,
            size=c.size,
            has_conflict=c.has_conflict,
            conflict_details=c.conflict_details,
        )
        for c in saved
    ]


@router.get("/{dataset_id}/golden")
async def get_golden_records(
    dataset_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get golden record suggestions for all clusters."""
    dataset = await db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(404, "Dataset not found")

    stmt = select(Cluster).where(Cluster.dataset_id == dataset_id)
    result = await db.execute(stmt)
    clusters = list(result.scalars().all())

    if not clusters:
        raise HTTPException(404, "No clusters found. Run clustering first.")

    # Load the source data
    df = read_file(Path(dataset.filepath))
    columns = list(df.columns)

    # Generate or return persisted golden records
    responses = []
    for cluster_obj in clusters:
        if cluster_obj.golden_record:
            golden = cluster_obj.golden_record
        else:
            records = [
                df.iloc[idx].to_dict()
                for idx in cluster_obj.record_indices
                if idx < len(df)
            ]
            golden = generate_golden_record(records, columns)
            cluster_obj.golden_record = golden
            await db.flush()

        overrides = cluster_obj.golden_overrides or {}
        # Apply overrides on top of golden record
        merged = {**golden, **overrides}

        responses.append(GoldenRecordResponse(
            cluster_id=cluster_obj.id,
            golden_record=merged,
            overrides=overrides,
        ))

    return responses


@router.put("/{dataset_id}/golden/{cluster_id}")
async def update_golden_record(
    dataset_id: int,
    cluster_id: int,
    update: GoldenRecordUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Override golden record fields for a specific cluster."""
    cluster = await db.get(Cluster, cluster_id)
    if not cluster or cluster.dataset_id != dataset_id:
        raise HTTPException(404, "Cluster not found")

    existing_overrides = cluster.golden_overrides or {}
    existing_overrides.update(update.field_overrides)
    cluster.golden_overrides = existing_overrides

    await db.flush()

    golden = cluster.golden_record or {}
    merged = {**golden, **existing_overrides}

    return GoldenRecordResponse(
        cluster_id=cluster.id,
        golden_record=merged,
        overrides=existing_overrides,
    )
