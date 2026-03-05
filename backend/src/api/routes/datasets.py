from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.api.schemas import (
    ColumnProfileResponse,
    ColumnTypeOverride,
    DatasetModeEnum,
    DatasetProfileResponse,
    DatasetUploadResponse,
    SemanticTypeEnum,
    ValidationResultResponse,
)
from src.data.ingestion import ingest_file
from src.data.profiler import DEFAULT_METHODS, profile_columns
from src.data.validation import sample_dataframe, validate_dataframe
from src.database import get_db
from src.models import ColumnProfile, Dataset, DatasetMode, ProcessingPhase, ProcessingStatus
from src.utils.safety import validate_file_type

router = APIRouter(prefix="/datasets", tags=["datasets"])


@router.post("/upload", response_model=DatasetUploadResponse)
async def upload_dataset(
    file: UploadFile,
    file2: UploadFile | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Upload one CSV/Excel file (dedup mode) or two files (crossmatch mode)."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")

    valid, error = validate_file_type(file.filename)
    if not valid:
        raise HTTPException(status_code=400, detail=error)

    # Read primary file
    filepath, df = await ingest_file(file)

    validation = validate_dataframe(df)
    if not validation.is_valid:
        raise HTTPException(status_code=400, detail="; ".join(validation.errors))

    was_sampled = validation.exceeds_limit
    original_row_count = validation.original_row_count
    if was_sampled:
        df = sample_dataframe(df)

    mode = DatasetMode.CROSSMATCH if file2 else DatasetMode.DEDUP

    # Create dataset record
    dataset = Dataset(
        name=filepath.stem,
        filename=file.filename,
        filepath=str(filepath),
        mode=mode,
        row_count=len(df),
        was_sampled=was_sampled,
        original_row_count=original_row_count,
    )

    # Handle secondary file for crossmatch
    secondary_columns: list[str] = []
    if file2 and file2.filename:
        valid2, error2 = validate_file_type(file2.filename)
        if not valid2:
            raise HTTPException(status_code=400, detail=f"Secondary file: {error2}")

        filepath2, df2 = await ingest_file(file2)
        validation2 = validate_dataframe(df2)
        if not validation2.is_valid:
            msg = f"Secondary file: {'; '.join(validation2.errors)}"
            raise HTTPException(status_code=400, detail=msg)

        if validation2.exceeds_limit:
            df2 = sample_dataframe(df2)

        dataset.secondary_filename = file2.filename
        dataset.secondary_filepath = str(filepath2)
        dataset.secondary_row_count = len(df2)
        secondary_columns = list(df2.columns)

        # Profile secondary columns
        secondary_profiles = profile_columns(df2)
        for p in secondary_profiles:
            dataset.column_profiles.append(
                ColumnProfile(
                    column_name=p.column_name,
                    semantic_type=p.semantic_type.value,
                    null_count=p.null_count,
                    unique_count=p.unique_count,
                    avg_length=p.avg_length,
                    sample_values=p.sample_values,
                    is_secondary=True,
                )
            )

    # Profile primary columns
    profiles = profile_columns(df)
    for p in profiles:
        dataset.column_profiles.append(
            ColumnProfile(
                column_name=p.column_name,
                semantic_type=p.semantic_type.value,
                null_count=p.null_count,
                unique_count=p.unique_count,
                avg_length=p.avg_length,
                sample_values=p.sample_values,
                is_secondary=False,
            )
        )

    # Create processing status
    dataset.processing_status = ProcessingStatus(phase=ProcessingPhase.PROFILED)

    db.add(dataset)
    await db.flush()

    all_columns = list(df.columns) + secondary_columns

    # Build profile responses for the upload response
    profile_responses = [
        ColumnProfileResponse(
            column_name=p.column_name,
            semantic_type=SemanticTypeEnum(p.semantic_type.value),
            null_count=p.null_count,
            unique_count=p.unique_count,
            avg_length=p.avg_length,
            sample_values=p.sample_values,
        )
        for p in profiles
    ]

    validation_response = ValidationResultResponse(
        is_valid=validation.is_valid,
        row_count=validation.row_count,
        exceeds_limit=validation.exceeds_limit,
        empty_columns=validation.empty_columns,
        constant_columns=validation.constant_columns,
        warnings=validation.warnings,
    )

    return DatasetUploadResponse(
        dataset_id=dataset.id,
        name=dataset.name,
        filename=dataset.filename,
        mode=DatasetModeEnum(dataset.mode.value),
        row_count=dataset.row_count,
        was_sampled=dataset.was_sampled,
        original_row_count=dataset.original_row_count,
        secondary_filename=dataset.secondary_filename,
        secondary_row_count=dataset.secondary_row_count,
        column_count=len(all_columns),
        columns=all_columns,
        profiles=profile_responses,
        validation=validation_response,
    )


@router.get("/{dataset_id}/profile", response_model=DatasetProfileResponse)
async def get_dataset_profile(dataset_id: int, db: AsyncSession = Depends(get_db)):
    """Get column profiles and type detection results for a dataset."""
    stmt = (
        select(Dataset)
        .options(selectinload(Dataset.column_profiles))
        .where(Dataset.id == dataset_id)
    )
    result = await db.execute(stmt)
    dataset = result.scalar_one_or_none()

    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    primary = []
    secondary = []
    for cp in dataset.column_profiles:
        item = ColumnProfileResponse(
            column_name=cp.column_name,
            semantic_type=SemanticTypeEnum(cp.semantic_type),
            null_count=cp.null_count,
            unique_count=cp.unique_count,
            avg_length=cp.avg_length,
            sample_values=cp.sample_values or [],
            is_secondary=cp.is_secondary,
        )
        if cp.is_secondary:
            secondary.append(item)
        else:
            primary.append(item)

    return DatasetProfileResponse(
        dataset_id=dataset.id,
        name=dataset.name,
        mode=DatasetModeEnum(dataset.mode.value),
        row_count=dataset.row_count,
        columns=primary,
        secondary_columns=secondary,
    )


@router.put("/{dataset_id}/profile/override")
async def override_column_type(
    dataset_id: int,
    override: ColumnTypeOverride,
    db: AsyncSession = Depends(get_db),
):
    """Override the detected semantic type for a column."""
    stmt = select(ColumnProfile).where(
        ColumnProfile.dataset_id == dataset_id,
        ColumnProfile.column_name == override.column_name,
    )
    result = await db.execute(stmt)
    col_profile = result.scalar_one_or_none()

    if not col_profile:
        raise HTTPException(status_code=404, detail=f"Column '{override.column_name}' not found")

    col_profile.semantic_type = override.semantic_type.value
    return {
        "status": "updated",
        "column": override.column_name,
        "type": override.semantic_type.value,
    }


@router.get("/{dataset_id}/methods")
async def get_default_methods(dataset_id: int, db: AsyncSession = Depends(get_db)):
    """Get default comparison methods for each column based on detected types."""
    stmt = (
        select(Dataset)
        .options(selectinload(Dataset.column_profiles))
        .where(Dataset.id == dataset_id)
    )
    result = await db.execute(stmt)
    dataset = result.scalar_one_or_none()

    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    from src.data.profiler import SemanticType as SemType

    methods = {}
    for cp in dataset.column_profiles:
        try:
            st = SemType(cp.semantic_type)
        except ValueError:
            st = SemType.OTHER
        methods[cp.column_name] = DEFAULT_METHODS.get(
            st, DEFAULT_METHODS[SemType.OTHER],
        )

    return {"dataset_id": dataset_id, "default_methods": methods}
