import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select, update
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
    CandidatePair,
    Dataset,
    MatchConfig,
    ProcessingPhase,
    ProcessingStatus,
)

logger = logging.getLogger(__name__)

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


@router.post("/{dataset_id}/run")
async def run_phase1(
    dataset_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Start Phase 1: blocking, feature engineering, Fellegi-Sunter, labeling set.

    Runs the full pipeline as a background task so the client can poll /status
    for progress updates.
    """
    stmt = (
        select(Dataset)
        .options(
            selectinload(Dataset.match_config),
            selectinload(Dataset.processing_status),
            selectinload(Dataset.column_profiles),
        )
        .where(Dataset.id == dataset_id)
    )
    result = await db.execute(stmt)
    dataset = result.scalar_one_or_none()
    if not dataset:
        raise HTTPException(404, "Dataset not found")

    if not dataset.match_config:
        raise HTTPException(
            400, "Dataset not configured. Call /configure first.",
        )

    # Mark as blocking phase
    if dataset.processing_status:
        dataset.processing_status.phase = ProcessingPhase.BLOCKING
        dataset.processing_status.progress = 0.0
        dataset.processing_status.message = "Starting Phase 1 pipeline..."
        dataset.processing_status.error = None
    else:
        dataset.processing_status = ProcessingStatus(
            dataset_id=dataset_id,
            phase=ProcessingPhase.BLOCKING,
            message="Starting Phase 1 pipeline...",
        )
    await db.flush()

    background_tasks.add_task(
        _run_phase1_pipeline, dataset_id,
    )

    return {"status": "started", "dataset_id": dataset_id}


async def _run_phase1_pipeline(dataset_id: int) -> None:
    """Execute the full Phase 1 pipeline: block → features → EM → FS → labeling set."""
    from pathlib import Path

    import numpy as np

    from src.config import settings
    from src.data.ingestion import read_file
    from src.database import async_session_factory
    from src.matching.blocking import BlockingRule, generate_candidate_pairs
    from src.matching.comparison import ComparisonEngine
    from src.matching.fellegi_sunter.classification import classify_pairs
    from src.matching.fellegi_sunter.em_estimation import estimate_m_u_probabilities
    from src.matching.fellegi_sunter.scoring import compute_match_weights, score_all_pairs
    from src.matching.labeling.selector import select_labeling_set
    from src.matching.labeling.store import create_labeling_set

    async with async_session_factory() as db:
        try:
            # Load dataset and config
            stmt = (
                select(Dataset)
                .options(
                    selectinload(Dataset.match_config),
                    selectinload(Dataset.processing_status),
                )
                .where(Dataset.id == dataset_id)
            )
            result = await db.execute(stmt)
            dataset = result.scalar_one_or_none()
            if not dataset:
                return

            status = dataset.processing_status
            config = dataset.match_config

            # Load data from disk
            df = read_file(Path(dataset.filepath))
            df2 = None
            if dataset.secondary_filepath:
                df2 = read_file(Path(dataset.secondary_filepath))

            n_rows = len(df)
            total_possible = n_rows * (n_rows - 1) // 2 if df2 is None else n_rows * len(df2)

            # --- Step 1: Blocking ---
            status.phase = ProcessingPhase.BLOCKING
            status.progress = 0.1
            status.message = "Generating candidate pairs via blocking..."
            status.total_pairs = total_possible
            await db.flush()

            blocking_rules = [
                BlockingRule(
                    columns=r["columns"],
                    method=r["method"],
                    params=r.get("params", {}),
                )
                for r in config.blocking_rules
            ]

            pairs, blocking_stats = generate_candidate_pairs(
                df, blocking_rules,
                max_pairs=settings.max_candidate_pairs,
                df2=df2,
            )

            status.candidate_pairs = blocking_stats.candidate_pairs
            status.blocking_rules_used = blocking_stats.rules_used
            status.progress = 0.2
            status.message = (
                f"Blocking reduced {total_possible:,} potential comparisons "
                f"to {blocking_stats.candidate_pairs:,} candidate pairs "
                f"using {blocking_stats.rules_used} blocking rules"
            )
            await db.flush()

            if not pairs:
                status.phase = ProcessingPhase.FAILED
                status.error = (
                    "Blocking produced zero candidate pairs. "
                    "Try relaxing your blocking rules."
                )
                await db.commit()
                return

            # --- Step 2: Feature computation ---
            status.phase = ProcessingPhase.COMPARING
            status.progress = 0.3
            status.message = (
                f"Computing comparison features for {len(pairs):,} pairs..."
            )
            await db.flush()

            engine = ComparisonEngine(config.column_configs)
            feature_matrix = engine.compare_all_pairs(df, pairs, df2=df2)

            status.features_computed = len(engine.feature_names())
            status.progress = 0.5
            status.message = (
                f"Computed {len(engine.feature_names())} features "
                f"for {len(pairs):,} pairs"
            )
            await db.flush()

            # --- Step 3: EM estimation ---
            status.phase = ProcessingPhase.FELLEGI_SUNTER
            status.progress = 0.6
            status.message = "Running Fellegi-Sunter EM estimation..."
            await db.flush()

            em_result = estimate_m_u_probabilities(
                feature_matrix,
                max_iterations=settings.em_max_iterations,
                convergence_threshold=settings.em_convergence_threshold,
            )

            # --- Step 4: Scoring ---
            status.progress = 0.7
            status.message = "Computing match weights and scoring pairs..."
            await db.flush()

            weights = compute_match_weights(em_result)
            scores = score_all_pairs(feature_matrix, weights)

            # --- Step 5: Classification ---
            fs_result = classify_pairs(scores)

            status.progress = 0.8
            status.message = (
                f"Fellegi-Sunter: {fs_result.match_count} matches, "
                f"{fs_result.uncertain_count} uncertain, "
                f"{fs_result.non_match_count} non-matches"
            )
            await db.flush()

            # --- Step 6: Persist candidate pairs ---
            status.progress = 0.85
            status.message = "Saving candidate pairs to database..."
            await db.flush()

            # Delete any existing candidate pairs for this dataset
            existing_stmt = select(CandidatePair).where(
                CandidatePair.dataset_id == dataset_id,
            )
            existing_result = await db.execute(existing_stmt)
            for old_pair in existing_result.scalars().all():
                await db.delete(old_pair)
            await db.flush()

            pair_id_map: dict[int, int] = {}
            for pair_idx, (idx_a, idx_b) in enumerate(pairs):
                features_dict = feature_matrix.iloc[pair_idx].to_dict()
                # Convert numpy types to native Python for JSON serialization
                clean_features = {}
                for k, v in features_dict.items():
                    if isinstance(v, (np.integer,)):
                        clean_features[k] = int(v)
                    elif isinstance(v, (np.floating,)):
                        clean_features[k] = float(v)
                    elif isinstance(v, (np.bool_,)):
                        clean_features[k] = bool(v)
                    else:
                        clean_features[k] = v

                cp = CandidatePair(
                    dataset_id=dataset_id,
                    record_a_idx=idx_a,
                    record_b_idx=idx_b,
                    features=clean_features,
                    fs_score=float(scores[pair_idx]),
                    fs_classification=fs_result.classifications[pair_idx],
                    final_classification=fs_result.classifications[pair_idx],
                )
                db.add(cp)
                await db.flush()
                pair_id_map[pair_idx] = cp.id

            # --- Step 7: Select labeling set ---
            status.progress = 0.9
            status.message = "Selecting labeling set for human review..."
            await db.flush()

            selections = select_labeling_set(
                classifications=fs_result.classifications,
                scores=scores,
                total_size=settings.default_labeling_set_size,
            )

            await create_labeling_set(
                db, dataset_id, selections, pair_id_map,
            )

            # --- Done ---
            status.phase = ProcessingPhase.LABELING_READY
            status.progress = 1.0
            status.message = (
                f"Phase 1 complete. {len(selections)} pairs selected for labeling. "
                f"({fs_result.match_count} matches, "
                f"{fs_result.uncertain_count} uncertain, "
                f"{fs_result.non_match_count} non-matches)"
            )
            await db.commit()

            logger.info(
                "Phase 1 complete for dataset %d: %d pairs, %d labeling entries",
                dataset_id, len(pairs), len(selections),
            )

        except Exception:
            logger.exception("Phase 1 pipeline failed for dataset %d", dataset_id)
            try:
                status_stmt = (
                    update(ProcessingStatus)
                    .where(ProcessingStatus.dataset_id == dataset_id)
                    .values(
                        phase=ProcessingPhase.FAILED,
                        error="Pipeline failed. Check server logs for details.",
                    )
                )
                await db.execute(status_stmt)
                await db.commit()
            except Exception:
                logger.exception(
                    "Failed to update status after pipeline error for dataset %d",
                    dataset_id,
                )
