import enum
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class DatasetMode(enum.StrEnum):
    DEDUP = "dedup"
    CROSSMATCH = "crossmatch"


class ProcessingPhase(enum.StrEnum):
    UPLOADED = "uploaded"
    PROFILED = "profiled"
    CONFIGURED = "configured"
    BLOCKING = "blocking"
    COMPARING = "comparing"
    FELLEGI_SUNTER = "fellegi_sunter"
    LABELING_READY = "labeling_ready"
    TRAINING = "training"
    TRAINED = "trained"
    CLUSTERING = "clustering"
    COMPLETE = "complete"
    FAILED = "failed"


class PairClassification(enum.StrEnum):
    MATCH = "match"
    NON_MATCH = "non_match"
    POSSIBLE = "possible"


class LabelDecision(enum.StrEnum):
    SAME = "same"
    DIFFERENT = "different"
    SKIP = "skip"


class LabelingSource(enum.StrEnum):
    HIGH_CONFIDENCE_MATCH = "high_confidence_match"
    HIGH_CONFIDENCE_NON_MATCH = "high_confidence_non_match"
    UNCERTAIN = "uncertain"


class MergeStrategy(enum.StrEnum):
    MOST_COMPLETE = "most_complete"
    MOST_RECENT = "most_recent"
    MOST_FREQUENT = "most_frequent"
    PRIMARY_SOURCE = "primary_source"


class Dataset(Base):
    __tablename__ = "datasets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255))
    filename: Mapped[str] = mapped_column(String(255))
    filepath: Mapped[str] = mapped_column(String(500))
    mode: Mapped[DatasetMode] = mapped_column(Enum(DatasetMode), default=DatasetMode.DEDUP)
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    was_sampled: Mapped[bool] = mapped_column(Boolean, default=False)
    original_row_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(UTC))

    # Secondary dataset for crossmatch mode
    secondary_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    secondary_filepath: Mapped[str | None] = mapped_column(String(500), nullable=True)
    secondary_row_count: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Column mapping for crossmatch (maps secondary columns to primary columns)
    column_mapping: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    # Relationships
    column_profiles: Mapped[list["ColumnProfile"]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan"
    )
    match_config: Mapped["MatchConfig | None"] = relationship(
        back_populates="dataset", cascade="all, delete-orphan", uselist=False
    )
    processing_status: Mapped["ProcessingStatus | None"] = relationship(
        back_populates="dataset", cascade="all, delete-orphan", uselist=False
    )


class ColumnProfile(Base):
    __tablename__ = "column_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"))
    column_name: Mapped[str] = mapped_column(String(255))
    semantic_type: Mapped[str] = mapped_column(String(50))
    null_count: Mapped[int] = mapped_column(Integer, default=0)
    unique_count: Mapped[int] = mapped_column(Integer, default=0)
    avg_length: Mapped[float] = mapped_column(Float, default=0.0)
    sample_values: Mapped[list | None] = mapped_column(JSON, nullable=True)
    is_secondary: Mapped[bool] = mapped_column(Boolean, default=False)

    dataset: Mapped["Dataset"] = relationship(back_populates="column_profiles")


class MatchConfig(Base):
    __tablename__ = "match_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), unique=True)

    # List of column comparison configs: [{column, methods, semantic_type}, ...]
    column_configs: Mapped[list] = mapped_column(JSON, default=list)

    # List of blocking rules: [{columns, method}, ...]
    blocking_rules: Mapped[list] = mapped_column(JSON, default=list)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(UTC))

    dataset: Mapped["Dataset"] = relationship(back_populates="match_config")


class CandidatePair(Base):
    __tablename__ = "candidate_pairs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), index=True)
    record_a_idx: Mapped[int] = mapped_column(Integer)
    record_b_idx: Mapped[int] = mapped_column(Integer)

    # Feature vector as JSON (all comparison features)
    features: Mapped[dict] = mapped_column(JSON, default=dict)

    # Fellegi-Sunter results
    fs_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    fs_classification: Mapped[str | None] = mapped_column(String(20), nullable=True)

    # Supervised model results
    model_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    model_classification: Mapped[str | None] = mapped_column(String(20), nullable=True)

    # Final classification (after human review overrides)
    final_classification: Mapped[str | None] = mapped_column(String(20), nullable=True)

    # Cluster assignment
    cluster_id: Mapped[int | None] = mapped_column(ForeignKey("clusters.id"), nullable=True)


class LabelingSetEntry(Base):
    __tablename__ = "labeling_set_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), index=True)
    pair_id: Mapped[int] = mapped_column(ForeignKey("candidate_pairs.id"))

    # Why this pair was selected (high_confidence_match, non_match, uncertain)
    source: Mapped[LabelingSource] = mapped_column(Enum(LabelingSource))

    # User's label
    decision: Mapped[LabelDecision | None] = mapped_column(Enum(LabelDecision), nullable=True)
    labeled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # For Phase 3 review entries (not from initial labeling set)
    is_review: Mapped[bool] = mapped_column(Boolean, default=False)

    pair: Mapped["CandidatePair"] = relationship()


class TrainedModel(Base):
    __tablename__ = "trained_models"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)

    # Serialized model (binary stored as path)
    model_path: Mapped[str] = mapped_column(String(500))

    # Training metadata
    training_size: Mapped[int] = mapped_column(Integer, default=0)
    feature_names: Mapped[list] = mapped_column(JSON, default=list)
    feature_importances: Mapped[dict] = mapped_column(JSON, default=dict)
    hyperparameters: Mapped[dict] = mapped_column(JSON, default=dict)

    # Performance metrics
    accuracy: Mapped[float | None] = mapped_column(Float, nullable=True)
    precision: Mapped[float | None] = mapped_column(Float, nullable=True)
    recall: Mapped[float | None] = mapped_column(Float, nullable=True)
    f1_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    brier_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(UTC))


class Cluster(Base):
    __tablename__ = "clusters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), index=True)
    cluster_label: Mapped[int] = mapped_column(Integer)
    record_indices: Mapped[list] = mapped_column(JSON, default=list)
    size: Mapped[int] = mapped_column(Integer, default=0)
    has_conflict: Mapped[bool] = mapped_column(Boolean, default=False)
    conflict_details: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Golden record field values
    golden_record: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    golden_overrides: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class ProcessingStatus(Base):
    __tablename__ = "processing_status"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), unique=True)
    phase: Mapped[ProcessingPhase] = mapped_column(
        Enum(ProcessingPhase), default=ProcessingPhase.UPLOADED
    )
    progress: Mapped[float] = mapped_column(Float, default=0.0)
    message: Mapped[str] = mapped_column(String(500), default="")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Statistics
    total_pairs: Mapped[int] = mapped_column(Integer, default=0)
    candidate_pairs: Mapped[int] = mapped_column(Integer, default=0)
    blocking_rules_used: Mapped[int] = mapped_column(Integer, default=0)
    features_computed: Mapped[int] = mapped_column(Integer, default=0)

    updated_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(UTC))

    dataset: Mapped["Dataset"] = relationship(back_populates="processing_status")
