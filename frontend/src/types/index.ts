/** Semantic type detected by the profiler. */
export type SemanticType =
  | "person_name"
  | "company_name"
  | "email"
  | "phone"
  | "street_address"
  | "city"
  | "state"
  | "postal_code"
  | "date"
  | "numeric_id"
  | "free_text"
  | "categorical"
  | "other";

/** Column profile returned by the backend. */
export interface ColumnProfile {
  column_name: string;
  semantic_type: SemanticType;
  null_count: number;
  unique_count: number;
  avg_length: number;
  sample_values: string[];
}

/** Dataset after upload. */
export interface Dataset {
  id: number;
  filename: string;
  row_count: number;
  column_count: number;
  filepath: string;
  created_at: string;
  profiles: ColumnProfile[];
}

/** Upload response from backend. */
export interface DatasetUploadResponse {
  dataset_id: number;
  filename: string;
  row_count: number;
  column_count: number;
  columns: string[];
  profiles: ColumnProfile[];
  validation: ValidationResult;
}

export interface ValidationResult {
  is_valid: boolean;
  row_count: number;
  exceeds_limit: boolean;
  empty_columns: string[];
  constant_columns: string[];
  warnings: string[];
}

/** Column match configuration. */
export interface ColumnConfig {
  column: string;
  methods: string[];
  semantic_type?: SemanticType;
}

/** Blocking rule. */
export interface BlockingRule {
  column: string;
  method: string;
  params?: Record<string, unknown>;
}

/** Match configuration request. */
export interface MatchConfigRequest {
  columns: ColumnConfig[];
  blocking_rules?: BlockingRule[];
  mode?: "dedup" | "crossmatch";
}

/** Match configuration response. */
export interface MatchConfigResponse {
  config_id: number;
  dataset_id: number;
  columns: ColumnConfig[];
  blocking_rules: BlockingRule[];
  mode: string;
}

/** Processing status phases. */
export type ProcessingPhase =
  | "blocking"
  | "comparing"
  | "features"
  | "fellegi_sunter"
  | "classification"
  | "labeling_set"
  | "labeling_ready"
  | "training"
  | "trained"
  | "prediction"
  | "clustering"
  | "complete"
  | "failed"
  | "error";

/** Processing status. */
export interface ProcessingStatus {
  dataset_id: number;
  phase: ProcessingPhase;
  progress: number;
  message: string;
  total_pairs?: number;
  candidate_pairs?: number;
  blocking_rules_used?: number;
}

/** A candidate pair for review/labeling. */
export interface PairForReview {
  pair_id: number;
  record_a_idx: number;
  record_b_idx: number;
  record_a: Record<string, unknown>;
  record_b: Record<string, unknown>;
  features: Record<string, number | boolean>;
  fs_score?: number;
  fs_classification?: string;
  model_score?: number;
  model_classification?: string;
}

/** Label submission. */
export interface LabelSubmission {
  pair_id: number;
  label: "match" | "non_match";
}

/** Training result. */
export interface TrainingResult {
  model_id: number;
  dataset_id: number;
  training_size: number;
  match_count: number;
  non_match_count: number;
  accuracy?: number;
  precision?: number;
  recall?: number;
  f1?: number;
  brier_score?: number;
  feature_importance: FeatureImportance[];
  match_threshold: number;
  non_match_threshold: number;
}

export interface FeatureImportance {
  feature: string;
  importance: number;
}

/** Results summary. */
export interface ResultsSummary {
  total_pairs: number;
  match_count: number;
  non_match_count: number;
  possible_count: number;
  labeled_count: number;
  model_trained: boolean;
  fs_score_distribution?: ScoreDistribution;
  model_score_distribution?: ScoreDistribution;
  feature_importances?: FeatureImportance[];
  model_metrics?: Record<string, number | null>;
  fs_vs_model_changes?: Record<string, number>;
}

export interface ScoreDistribution {
  bins: number[];
  counts: number[];
}

/** Cluster of duplicate records. */
export interface Cluster {
  cluster_id: number;
  cluster_label: number;
  size: number;
  has_conflict: boolean;
  conflict_details?: string;
}

/** Golden record for a cluster. */
export interface GoldenRecord {
  cluster_id: number;
  golden_record: Record<string, unknown>;
  overrides: Record<string, unknown>;
}

/** Export types. */
export type ExportType = "deduplicated" | "full" | "report" | "model" | "audit";

/** Workflow step. */
export type WorkflowStep =
  | "upload"
  | "configure"
  | "processing"
  | "labeling"
  | "training"
  | "results"
  | "review"
  | "clusters"
  | "golden"
  | "export";
