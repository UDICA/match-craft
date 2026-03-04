from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings
from src.data.ingestion import read_file
from src.database import get_db
from src.export.audit import export_audit
from src.export.csv_export import export_deduplicated, export_full
from src.export.model_export import export_model
from src.export.report import export_match_report
from src.models import (
    CandidatePair,
    Cluster,
    Dataset,
    LabelingSetEntry,
    ProcessingStatus,
    TrainedModel,
)
from src.resolution.golden_record import generate_golden_records_for_clusters

router = APIRouter(prefix="/datasets", tags=["export"])


@router.get("/{dataset_id}/export/{export_type}")
async def export_dataset(
    dataset_id: int,
    export_type: str,
    db: AsyncSession = Depends(get_db),
):
    """Export dataset in various formats."""
    dataset = await db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(404, "Dataset not found")

    export_dir = settings.upload_dir / "exports"
    export_dir.mkdir(parents=True, exist_ok=True)

    if export_type == "deduplicated":
        return await _export_deduplicated(dataset, db, export_dir)
    elif export_type == "full":
        return await _export_full(dataset, db, export_dir)
    elif export_type == "report":
        return await _export_report(dataset, db, export_dir)
    elif export_type == "model":
        return await _export_model(dataset, db, export_dir)
    elif export_type == "audit":
        return await _export_audit(dataset, db, export_dir)
    else:
        raise HTTPException(
            400,
            f"Unknown export type: {export_type}. "
            "Valid types: deduplicated, full, report, model, audit",
        )


async def _export_deduplicated(
    dataset: Dataset,
    db: AsyncSession,
    export_dir: Path,
) -> FileResponse:
    """Export deduplicated dataset with golden records."""
    df = read_file(Path(dataset.filepath))
    columns = list(df.columns)

    stmt = select(Cluster).where(Cluster.dataset_id == dataset.id)
    result = await db.execute(stmt)
    clusters = list(result.scalars().all())

    cluster_dicts = [
        {
            "cluster_label": c.cluster_label,
            "record_indices": c.record_indices,
            "size": c.size,
        }
        for c in clusters
    ]

    golden_records = generate_golden_records_for_clusters(
        cluster_dicts, df, columns,
    )

    result_df = export_deduplicated(df, cluster_dicts, golden_records, columns)
    output_path = export_dir / f"deduplicated_{dataset.id}.csv"
    result_df.to_csv(output_path, index=False)

    return FileResponse(
        path=str(output_path),
        filename=f"{dataset.name}_deduplicated.csv",
        media_type="text/csv",
    )


async def _export_full(
    dataset: Dataset,
    db: AsyncSession,
    export_dir: Path,
) -> FileResponse:
    """Export full dataset with cluster assignments."""
    df = read_file(Path(dataset.filepath))

    stmt = select(Cluster).where(Cluster.dataset_id == dataset.id)
    result = await db.execute(stmt)
    clusters = list(result.scalars().all())

    cluster_dicts = [
        {
            "cluster_label": c.cluster_label,
            "record_indices": c.record_indices,
            "size": c.size,
        }
        for c in clusters
    ]

    result_df = export_full(df, cluster_dicts)
    output_path = export_dir / f"full_{dataset.id}.csv"
    result_df.to_csv(output_path, index=False)

    return FileResponse(
        path=str(output_path),
        filename=f"{dataset.name}_full.csv",
        media_type="text/csv",
    )


async def _export_report(
    dataset: Dataset,
    db: AsyncSession,
    export_dir: Path,
) -> FileResponse:
    """Export match report with all pair comparisons."""
    stmt = select(CandidatePair).where(
        CandidatePair.dataset_id == dataset.id,
    )
    result = await db.execute(stmt)
    pairs = list(result.scalars().all())

    pairs_data = [
        {
            "pair_id": p.id,
            "record_a_idx": p.record_a_idx,
            "record_b_idx": p.record_b_idx,
            "features": p.features or {},
            "fs_score": p.fs_score,
            "fs_classification": p.fs_classification,
            "model_probability": p.model_probability,
            "model_classification": p.model_classification,
            "final_classification": p.final_classification,
        }
        for p in pairs
    ]

    output_path = export_dir / f"report_{dataset.id}.csv"
    export_match_report(pairs_data, output_path)

    return FileResponse(
        path=str(output_path),
        filename=f"{dataset.name}_match_report.csv",
        media_type="text/csv",
    )


async def _export_model(
    dataset: Dataset,
    db: AsyncSession,
    export_dir: Path,
) -> FileResponse:
    """Export trained model for reuse."""
    stmt = (
        select(TrainedModel)
        .where(TrainedModel.dataset_id == dataset.id)
        .order_by(TrainedModel.version.desc())
        .limit(1)
    )
    result = await db.execute(stmt)
    trained = result.scalar_one_or_none()

    if not trained:
        raise HTTPException(404, "No trained model found")

    output_path = export_dir / f"model_{dataset.id}_v{trained.version}.pkl"
    export_model(trained.model_path, trained.feature_names, output_path)

    return FileResponse(
        path=str(output_path),
        filename=f"{dataset.name}_model_v{trained.version}.pkl",
        media_type="application/octet-stream",
    )


async def _export_audit(
    dataset: Dataset,
    db: AsyncSession,
    export_dir: Path,
) -> FileResponse:
    """Export audit summary."""
    # Gather stats
    stmt = select(ProcessingStatus).where(
        ProcessingStatus.dataset_id == dataset.id,
    )
    result = await db.execute(stmt)
    status = result.scalar_one_or_none()

    stmt = select(CandidatePair).where(
        CandidatePair.dataset_id == dataset.id,
    )
    result = await db.execute(stmt)
    pairs = list(result.scalars().all())

    stmt = (
        select(LabelingSetEntry)
        .where(
            LabelingSetEntry.dataset_id == dataset.id,
            LabelingSetEntry.decision.isnot(None),
        )
    )
    result = await db.execute(stmt)
    labeled = list(result.scalars().all())

    stmt = (
        select(TrainedModel)
        .where(TrainedModel.dataset_id == dataset.id)
        .order_by(TrainedModel.version.desc())
        .limit(1)
    )
    result = await db.execute(stmt)
    trained = result.scalar_one_or_none()

    stmt = select(Cluster).where(Cluster.dataset_id == dataset.id)
    result = await db.execute(stmt)
    clusters = list(result.scalars().all())

    # Count classifications
    fs_matches = sum(1 for p in pairs if p.fs_classification == "match")
    fs_uncertain = sum(1 for p in pairs if p.fs_classification == "uncertain")
    fs_non = sum(1 for p in pairs if p.fs_classification == "non_match")
    final_matches = sum(1 for p in pairs if p.final_classification == "match")
    final_possible = sum(1 for p in pairs if p.final_classification == "possible")
    final_non = sum(1 for p in pairs if p.final_classification == "non_match")

    stats = {
        "dataset_name": dataset.name,
        "total_records": dataset.row_count,
        "candidate_pairs": status.candidate_pairs if status else len(pairs),
        "blocking_rules_used": status.blocking_rules_used if status else 0,
        "features_computed": status.features_computed if status else 0,
        "fs_matches": fs_matches,
        "fs_uncertain": fs_uncertain,
        "fs_non_matches": fs_non,
        "labeled_pairs": len(labeled),
        "model_version": trained.version if trained else "N/A",
        "model_accuracy": trained.accuracy or 0 if trained else 0,
        "model_f1": trained.f1_score or 0 if trained else 0,
        "model_brier": trained.brier_score or 0 if trained else 0,
        "final_matches": final_matches,
        "final_possible": final_possible,
        "final_non_matches": final_non,
        "clusters_found": len(clusters),
        "golden_records_generated": sum(
            1 for c in clusters if c.golden_record
        ),
    }

    output_path = export_dir / f"audit_{dataset.id}.md"
    export_audit(stats, output_path)

    return FileResponse(
        path=str(output_path),
        filename=f"{dataset.name}_audit.md",
        media_type="text/markdown",
    )
