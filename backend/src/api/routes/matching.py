from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.api.schemas import (
    BlockingRuleConfig,
    ColumnComparisonConfig,
    MatchConfigRequest,
    MatchConfigResponse,
    ProcessingStatusResponse,
)
from src.data.profiler import DEFAULT_METHODS, SemanticType
from src.database import get_db
from src.models import (
    Dataset,
    MatchConfig,
    ProcessingPhase,
    ProcessingStatus,
)

router = APIRouter(prefix="/datasets", tags=["matching"])


@router.post(
    "/{dataset_id}/configure",
    response_model=MatchConfigResponse,
)
async def configure_matching(
    dataset_id: int,
    config: MatchConfigRequest,
    db: AsyncSession = Depends(get_db),
):
    """Set match configuration for a dataset."""
    stmt = (
        select(Dataset)
        .options(
            selectinload(Dataset.column_profiles),
            selectinload(Dataset.match_config),
            selectinload(Dataset.processing_status),
        )
        .where(Dataset.id == dataset_id)
    )
    result = await db.execute(stmt)
    dataset = result.scalar_one_or_none()
    if not dataset:
        raise HTTPException(404, "Dataset not found")

    # Validate columns exist
    valid_cols = {
        cp.column_name for cp in dataset.column_profiles
    }
    for cc in config.column_configs:
        if cc.column not in valid_cols:
            raise HTTPException(
                400,
                f"Column '{cc.column}' not found in dataset",
            )

    # Auto-generate blocking rules if none provided
    blocking_rules = config.blocking_rules
    if not blocking_rules:
        col_types = {
            cp.column_name: SemanticType(cp.semantic_type)
            for cp in dataset.column_profiles
            if not cp.is_secondary
        }
        from src.matching.blocking import suggest_blocking_rules

        suggested = suggest_blocking_rules(col_types)
        blocking_rules = [
            BlockingRuleConfig(
                columns=r.columns,
                method=r.method,
                params=r.params,
            )
            for r in suggested
        ]

    # Fill in default methods if not specified
    col_configs_dicts = []
    for cc in config.column_configs:
        methods = cc.methods
        if not methods:
            cp = next(
                (
                    p for p in dataset.column_profiles
                    if p.column_name == cc.column
                ),
                None,
            )
            if cp:
                try:
                    st = SemanticType(cp.semantic_type)
                except ValueError:
                    st = SemanticType.OTHER
                methods = DEFAULT_METHODS.get(
                    st, DEFAULT_METHODS[SemanticType.OTHER],
                )
        col_configs_dicts.append({
            "column": cc.column,
            "methods": methods,
            "semantic_type": (
                cc.semantic_type.value if cc.semantic_type else None
            ),
            "secondary_column": cc.secondary_column,
        })

    blocking_dicts = [
        {
            "columns": br.columns,
            "method": br.method,
            "params": br.params,
        }
        for br in blocking_rules
    ]

    # Upsert match config
    if dataset.match_config:
        dataset.match_config.column_configs = col_configs_dicts
        dataset.match_config.blocking_rules = blocking_dicts
    else:
        dataset.match_config = MatchConfig(
            dataset_id=dataset_id,
            column_configs=col_configs_dicts,
            blocking_rules=blocking_dicts,
        )

    # Update processing status
    if dataset.processing_status:
        dataset.processing_status.phase = ProcessingPhase.CONFIGURED
    else:
        dataset.processing_status = ProcessingStatus(
            dataset_id=dataset_id,
            phase=ProcessingPhase.CONFIGURED,
        )

    await db.flush()

    return MatchConfigResponse(
        id=dataset.match_config.id,
        dataset_id=dataset_id,
        column_configs=[
            ColumnComparisonConfig(**c) for c in col_configs_dicts
        ],
        blocking_rules=[
            BlockingRuleConfig(**b) for b in blocking_dicts
        ],
        created_at=dataset.match_config.created_at,
    )


@router.get(
    "/{dataset_id}/status",
    response_model=ProcessingStatusResponse,
)
async def get_processing_status(
    dataset_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get processing status for a dataset."""
    stmt = select(ProcessingStatus).where(
        ProcessingStatus.dataset_id == dataset_id,
    )
    result = await db.execute(stmt)
    status = result.scalar_one_or_none()

    if not status:
        raise HTTPException(404, "Dataset not found")

    return ProcessingStatusResponse(
        phase=status.phase.value,
        progress=status.progress,
        message=status.message,
        error=status.error,
        total_pairs=status.total_pairs,
        candidate_pairs=status.candidate_pairs,
        blocking_rules_used=status.blocking_rules_used,
        features_computed=status.features_computed,
    )
