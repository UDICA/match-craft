from enum import StrEnum

from pydantic import BaseModel, Field

# ── Enums ──────────────────────────────────────────────────────────────────────


class DatasetModeEnum(StrEnum):
    DEDUP = "dedup"
    CROSSMATCH = "crossmatch"


class SemanticTypeEnum(StrEnum):
    PERSON_NAME = "person_name"
    COMPANY_NAME = "company_name"
    EMAIL = "email"
    PHONE = "phone"
    STREET_ADDRESS = "street_address"
    CITY = "city"
    STATE = "state"
    POSTAL_CODE = "postal_code"
    DATE = "date"
    NUMERIC_ID = "numeric_id"
    FREE_TEXT = "free_text"
    CATEGORICAL = "categorical"
    OTHER = "other"


class LabelDecisionEnum(StrEnum):
    SAME = "same"
    DIFFERENT = "different"
    SKIP = "skip"


class ExportTypeEnum(StrEnum):
    DEDUPLICATED = "deduplicated"
    FULL = "full"
    REPORT = "report"
    MODEL = "model"
    AUDIT = "audit"


# ── Dataset ────────────────────────────────────────────────────────────────────


class ValidationResultResponse(BaseModel):
    is_valid: bool
    row_count: int
    exceeds_limit: bool
    empty_columns: list[str]
    constant_columns: list[str]
    warnings: list[str]


class DatasetUploadResponse(BaseModel):
    dataset_id: int
    name: str
    filename: str
    mode: DatasetModeEnum
    row_count: int
    was_sampled: bool
    original_row_count: int | None = None
    secondary_filename: str | None = None
    secondary_row_count: int | None = None
    column_count: int
    columns: list[str]
    profiles: list["ColumnProfileResponse"] = Field(default_factory=list)
    validation: ValidationResultResponse | None = None


class DatabaseConnectRequest(BaseModel):
    connection_string: str
    table_name: str
    schema_name: str | None = None


# ── Column Profile ─────────────────────────────────────────────────────────────


class ColumnProfileResponse(BaseModel):
    column_name: str
    semantic_type: SemanticTypeEnum
    null_count: int
    unique_count: int
    avg_length: float
    sample_values: list[str] = Field(default_factory=list)
    is_secondary: bool = False


class DatasetProfileResponse(BaseModel):
    dataset_id: int
    name: str
    mode: DatasetModeEnum
    row_count: int
    columns: list[ColumnProfileResponse]
    secondary_columns: list[ColumnProfileResponse] = Field(default_factory=list)


class ColumnTypeOverride(BaseModel):
    column_name: str
    semantic_type: SemanticTypeEnum


# ── Match Configuration ───────────────────────────────────────────────────────


class ColumnComparisonConfig(BaseModel):
    column: str
    methods: list[str] = Field(
        description="Similarity methods to apply (e.g., jaro_winkler, levenshtein, exact, soundex)"
    )
    semantic_type: SemanticTypeEnum | None = None
    secondary_column: str | None = Field(
        None, description="Mapped column in secondary dataset (crossmatch mode)"
    )


class BlockingRuleConfig(BaseModel):
    columns: list[str] = Field(description="Columns to use for the blocking key")
    method: str = Field(
        description="How to generate the key (e.g., first_n_chars, exact, phonetic)"
    )
    params: dict = Field(default_factory=dict, description="Method-specific parameters")


class MatchConfigRequest(BaseModel):
    columns: list[ColumnComparisonConfig]
    blocking_rules: list[BlockingRuleConfig] = Field(default_factory=list)
    mode: DatasetModeEnum | None = None


class MatchConfigResponse(BaseModel):
    config_id: int
    dataset_id: int
    columns: list[ColumnComparisonConfig]
    blocking_rules: list[BlockingRuleConfig]
    mode: str | None = None


# ── Processing Status ──────────────────────────────────────────────────────────


class ProcessingStatusResponse(BaseModel):
    phase: str
    progress: float = Field(ge=0, le=1)
    message: str
    error: str | None = None
    total_pairs: int = 0
    candidate_pairs: int = 0
    blocking_rules_used: int = 0
    features_computed: int = 0


# ── Pair Review ────────────────────────────────────────────────────────────────


class RecordData(BaseModel):
    index: int
    values: dict[str, str | None]


class FieldComparison(BaseModel):
    column: str
    value_a: str | None
    value_b: str | None
    features: dict[str, float | bool | int | None]
    similarity_level: str = Field(description="high, medium, low, or missing")


class PairForReview(BaseModel):
    pair_id: int
    record_a: RecordData
    record_b: RecordData
    field_comparisons: list[FieldComparison]
    overall_score: float | None = None
    source: str | None = Field(
        None, description="Why this pair was selected for review"
    )
    phase: str = Field(description="labeling or review")


class LabelSubmission(BaseModel):
    pair_id: int
    label: str = Field(
        description="Label for this pair: match/non_match/skip (or same/different/skip)",
    )


class LabelBatchRequest(BaseModel):
    labels: list[LabelSubmission]


class LabelingSetResponse(BaseModel):
    dataset_id: int
    total_pairs: int
    labeled_count: int
    unlabeled_count: int
    pairs: list[PairForReview]


# ── Training & Results ─────────────────────────────────────────────────────────


class FeatureImportanceItem(BaseModel):
    feature: str
    importance: float


class ModelMetrics(BaseModel):
    accuracy: float | None = None
    precision: float | None = None
    recall: float | None = None
    f1_score: float | None = None
    brier_score: float | None = None


class TrainingResultResponse(BaseModel):
    model_version: int
    training_size: int
    metrics: ModelMetrics
    feature_importances: list[FeatureImportanceItem]


class ScoreDistributionBin(BaseModel):
    bin_start: float
    bin_end: float
    count: int


class ResultsSummaryResponse(BaseModel):
    dataset_id: int
    match_count: int
    possible_count: int
    non_match_count: int
    total_candidate_pairs: int
    total_pairs: int = 0
    labeled_count: int = 0
    model_trained: bool = False
    fs_score_distribution: list[ScoreDistributionBin] = Field(default_factory=list)
    model_score_distribution: list[ScoreDistributionBin] = Field(default_factory=list)
    feature_importances: list[FeatureImportanceItem] = Field(default_factory=list)
    model_metrics: ModelMetrics | None = None
    fs_vs_model_changes: dict[str, int] = Field(default_factory=dict)


# ── Clusters & Golden Records ──────────────────────────────────────────────────


class ClusterRecord(BaseModel):
    index: int
    values: dict[str, str | None]


class ClusterResponse(BaseModel):
    cluster_id: int
    cluster_label: int
    size: int
    has_conflict: bool
    conflict_details: str | None = None
    records: list[ClusterRecord] = Field(default_factory=list)


class GoldenRecordResponse(BaseModel):
    cluster_id: int
    golden_record: dict[str, str | None]
    field_sources: dict[str, int] = Field(
        default_factory=dict, description="Maps field name to record index chosen"
    )
    overrides: dict[str, str | None] = Field(default_factory=dict)


class GoldenRecordUpdate(BaseModel):
    field_overrides: dict[str, str | None]


# ── Export ─────────────────────────────────────────────────────────────────────


class ExportResponse(BaseModel):
    export_type: ExportTypeEnum
    filename: str
    download_url: str
