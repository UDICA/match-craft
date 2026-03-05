
import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.schemas import (
    FeatureImportanceItem,
    ModelMetrics,
    ResultsSummaryResponse,
    TrainingResultResponse,
)
from src.config import settings
from src.database import get_db
from src.models import (
    CandidatePair,
    LabelDecision,
    LabelingSetEntry,
    ProcessingPhase,
    ProcessingStatus,
    TrainedModel,
)
from src.utils.formatting import format_score_distribution

router = APIRouter(prefix="/datasets", tags=["training"])


@router.post("/{dataset_id}/train")
async def train_model(
    dataset_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Train supervised model on labeled pairs (Phase 2)."""
    from src.matching.supervised.importance import (
        extract_feature_importance,
    )
    from src.matching.supervised.model import MatchClassifier

    # Get labeled pairs
    stmt = (
        select(LabelingSetEntry)
        .where(
            LabelingSetEntry.dataset_id == dataset_id,
            LabelingSetEntry.decision.isnot(None),
            LabelingSetEntry.decision != LabelDecision.SKIP,
        )
    )
    result = await db.execute(stmt)
    labeled = list(result.scalars().all())

    if len(labeled) < settings.min_labels_for_training:
        raise HTTPException(
            400,
            f"Need at least {settings.min_labels_for_training} "
            f"labels, got {len(labeled)}",
        )

    # Build training data from labeled pairs
    pair_ids = [e.pair_id for e in labeled]
    stmt = select(CandidatePair).where(
        CandidatePair.id.in_(pair_ids),
    )
    result = await db.execute(stmt)
    pairs = {p.id: p for p in result.scalars().all()}

    x_rows = []
    y_labels = []
    for entry in labeled:
        pair = pairs.get(entry.pair_id)
        if not pair or not pair.features:
            continue
        x_rows.append(pair.features)
        y_labels.append(
            1 if entry.decision == LabelDecision.SAME else 0,
        )

    if len(x_rows) < settings.min_labels_for_training:
        raise HTTPException(
            400, "Not enough valid labeled pairs with features",
        )

    features_df = pd.DataFrame(x_rows)
    y = np.array(y_labels)

    # Train
    classifier = MatchClassifier()
    use_optuna = len(y) >= 50
    metrics = classifier.train(features_df, y, use_optuna=use_optuna)

    # Save model
    models_dir = settings.upload_dir / "models"
    models_dir.mkdir(parents=True, exist_ok=True)

    # Count existing models for versioning
    stmt = select(TrainedModel).where(
        TrainedModel.dataset_id == dataset_id,
    )
    result = await db.execute(stmt)
    existing = list(result.scalars().all())
    version = len(existing) + 1

    model_path = models_dir / f"model_{dataset_id}_v{version}.pkl"
    classifier.serialize(model_path)

    # Get feature importance
    importances = extract_feature_importance(
        classifier.model, classifier.feature_names,
    )

    # Save model record
    trained = TrainedModel(
        dataset_id=dataset_id,
        version=version,
        model_path=str(model_path),
        training_size=len(y),
        feature_names=classifier.feature_names,
        feature_importances={
            item["feature"]: item["importance"]
            for item in importances
        },
        hyperparameters=classifier.model.get_params()
        if classifier.model
        else {},
        accuracy=metrics.get("accuracy"),
        precision=metrics.get("precision"),
        recall=metrics.get("recall"),
        f1_score=metrics.get("f1"),
        brier_score=metrics.get("brier"),
    )
    db.add(trained)

    # Predict on ALL candidate pairs
    stmt = select(CandidatePair).where(
        CandidatePair.dataset_id == dataset_id,
    )
    result = await db.execute(stmt)
    all_pairs = list(result.scalars().all())

    all_features = [p.features for p in all_pairs if p.features]
    if all_features:
        features_all = pd.DataFrame(all_features)
        probas = classifier.predict_proba(features_all)
        classifications = classifier.classify(
            probas,
            settings.model_upper_threshold,
            settings.model_lower_threshold,
        )

        for pair, prob, cls in zip(
            all_pairs, probas, classifications,
        ):
            pair.model_probability = float(prob)
            pair.model_classification = cls
            # Set final classification (model overrides FS)
            pair.final_classification = cls

    # Update processing status
    stmt = (
        update(ProcessingStatus)
        .where(ProcessingStatus.dataset_id == dataset_id)
        .values(phase=ProcessingPhase.TRAINED)
    )
    await db.execute(stmt)
    await db.flush()

    return TrainingResultResponse(
        model_version=version,
        training_size=len(y),
        metrics=ModelMetrics(**metrics),
        feature_importances=[
            FeatureImportanceItem(**item) for item in importances
        ],
    )


@router.post("/{dataset_id}/retrain")
async def retrain_model(
    dataset_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Retrain model with additional labels (Phase 3)."""
    return await train_model(dataset_id, db)


@router.get("/{dataset_id}/results")
async def get_results(
    dataset_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get results summary including score distributions."""
    # Count classifications
    stmt = select(CandidatePair).where(
        CandidatePair.dataset_id == dataset_id,
    )
    result = await db.execute(stmt)
    pairs = list(result.scalars().all())

    if not pairs:
        raise HTTPException(404, "No results found")

    match_count = sum(
        1 for p in pairs if p.final_classification == "match"
    )
    possible_count = sum(
        1 for p in pairs if p.final_classification == "possible"
    )
    non_match_count = sum(
        1 for p in pairs
        if p.final_classification == "non_match"
    )

    # Score distributions
    fs_scores = [
        p.fs_score for p in pairs if p.fs_score is not None
    ]
    model_scores = [
        p.model_probability
        for p in pairs
        if p.model_probability is not None
    ]

    fs_dist = format_score_distribution(fs_scores)
    model_dist = format_score_distribution(model_scores)

    # Feature importances from latest model
    importances = []
    model_metrics = None
    stmt = (
        select(TrainedModel)
        .where(TrainedModel.dataset_id == dataset_id)
        .order_by(TrainedModel.version.desc())
        .limit(1)
    )
    result = await db.execute(stmt)
    latest_model = result.scalar_one_or_none()
    if latest_model:
        importances = [
            FeatureImportanceItem(feature=k, importance=v)
            for k, v in sorted(
                latest_model.feature_importances.items(),
                key=lambda x: x[1],
                reverse=True,
            )
        ]
        model_metrics = ModelMetrics(
            accuracy=latest_model.accuracy,
            precision=latest_model.precision,
            recall=latest_model.recall,
            f1_score=latest_model.f1_score,
            brier_score=latest_model.brier_score,
        )

    # FS vs model changes
    fs_vs_model = {"upgraded": 0, "downgraded": 0, "unchanged": 0}
    for p in pairs:
        if p.fs_classification and p.model_classification:
            if (
                p.fs_classification != "match"
                and p.model_classification == "match"
            ):
                fs_vs_model["upgraded"] += 1
            elif (
                p.fs_classification == "match"
                and p.model_classification != "match"
            ):
                fs_vs_model["downgraded"] += 1
            else:
                fs_vs_model["unchanged"] += 1

    # Count labeled entries
    stmt_labeled = select(LabelingSetEntry).where(
        LabelingSetEntry.dataset_id == dataset_id,
        LabelingSetEntry.decision.isnot(None),
    )
    result = await db.execute(stmt_labeled)
    labeled_count = len(list(result.scalars().all()))

    return ResultsSummaryResponse(
        dataset_id=dataset_id,
        match_count=match_count,
        possible_count=possible_count,
        non_match_count=non_match_count,
        total_candidate_pairs=len(pairs),
        total_pairs=len(pairs),
        labeled_count=labeled_count,
        model_trained=latest_model is not None,
        fs_score_distribution=fs_dist,
        model_score_distribution=model_dist,
        feature_importances=importances,
        model_metrics=model_metrics,
        fs_vs_model_changes=fs_vs_model,
    )
