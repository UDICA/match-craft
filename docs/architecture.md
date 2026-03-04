# Architecture

## Pipeline Overview

```
Upload --> Profile --> Configure --> Block --> Features --> Phase 1 (FS) --> Labeling --> Phase 2 (LightGBM) --> Review --> Retrain --> Cluster --> Golden Records --> Export
```

Each stage in the pipeline corresponds to a `ProcessingPhase` enum value tracked in the database. The system can be paused and resumed at any point — the user's progress (labels, model artifacts, cluster assignments) is durably persisted in SQLite.


## Backend Components

### Data Layer

| Module | Responsibility |
|---|---|
| `data/ingestion.py` | Parses CSV and Excel uploads into pandas DataFrames. Handles encoding detection, delimiter inference, and the 5,000-row sampling limit. Also reads from database tables via SQLAlchemy for PostgreSQL, MySQL, and SQLite sources. |
| `data/profiler.py` | Determines the semantic type of each column: `person_name`, `company_name`, `email`, `phone`, `street_address`, `city`, `postal_code`, `date`, `numeric_id`, `free_text`, `categorical`, `other`. Uses regex patterns (emails, phones, ZIP codes), value distribution analysis (high cardinality suggests names/addresses), and column name heuristics. Produces `ColumnProfile` records with null counts, unique counts, average lengths, and sample values. |
| `data/validation.py` | Enforces size limits, checks for required columns, detects empty or constant columns, and flags data quality issues before matching begins. |


### Matching Core

| Module | Responsibility |
|---|---|
| `matching/blocking.py` | Generates candidate pairs by grouping records on coarse blocking keys. Supports three methods: `first_n_chars` (first N characters of a field), `exact` (exact value match), and `phonetic` (Soundex of the first word). Multiple rules are combined via union — a pair is a candidate if it shares any blocking key. Reports `BlockingStats` with reduction ratio and per-rule pair counts. |
| `matching/comparison.py` | Orchestrates per-pair feature vector computation. For each candidate pair, iterates over the configured columns and their assigned methods, dispatches to the appropriate `FeatureComputer`, and assembles the full feature dict. Also computes cross-field aggregate features. The output is stored on each `CandidatePair` row. |


### Feature Computers

All feature computers implement the `FeatureComputer` abstract base class defined in `matching/features/base.py`. The ABC enforces two methods:

- `feature_names(column) -> list[str]` — declares which features this computer produces.
- `compute(value_a, value_b, column) -> dict[str, float|int|bool|None]` — computes features for a pair of values.

Computers register themselves via the `@register("method_name")` decorator. The `comparison.py` orchestrator looks up computers from this registry by name, which makes the system extensible — adding a new comparison method is a single class with a decorator, no changes to the orchestrator.

| Module | Methods registered | Key features produced |
|---|---|---|
| `features/string.py` | `jaro_winkler`, `levenshtein`, `cosine_ngram` | `{col}_jaro_winkler`, `{col}_levenshtein_norm`, `{col}_cosine_ngram`, `{col}_contains`, `{col}_startswith`, `{col}_length_diff`, `{col}_either_missing` |
| `features/phonetic.py` | `soundex`, `metaphone` | `{col}_soundex_match`, `{col}_metaphone_match` |
| `features/address.py` | `address` | `{col}_normalized_exact`, `{col}_token_overlap`, `{col}_jaro_winkler`, `{col}_contains`, `{col}_either_missing` |
| `features/exact.py` | `exact` | `{col}_exact`, `{col}_either_missing` |
| `features/numeric.py` | `numeric` | `{col}_abs_diff`, `{col}_rel_diff`, `{col}_transposed`, `{col}_exact`, `{col}_either_missing` |
| `features/date.py` | `date` | `{col}_exact`, `{col}_diff_days`, `{col}_within_tolerance`, `{col}_either_missing` |
| `features/cross_field.py` | (computed automatically) | `num_fields_exact_match`, `num_fields_missing`, `any_field_exact`, `all_fields_above_threshold` |


### Fellegi-Sunter (Phase 1)

| Module | Responsibility |
|---|---|
| `fellegi_sunter/em_estimation.py` | Estimates m-probabilities and u-probabilities using the EM algorithm. Discretizes continuous similarity features into agree/disagree at a configurable threshold (default 0.85), then iterates E-step (posterior match probability per pair via Bayes' rule) and M-step (re-estimate m, u, and prior p) until convergence or a maximum iteration count. Returns an `EMResult` with per-feature m/u estimates, converged prior, and convergence status. |
| `fellegi_sunter/scoring.py` | Computes per-pair composite scores as the sum of log2(m/u) weights across all features. Agreement contributes log2(m_j/u_j); disagreement contributes log2((1-m_j)/(1-u_j)). |
| `fellegi_sunter/classification.py` | Classifies pairs into `match`, `non_match`, or `uncertain` based on upper and lower score thresholds. Threshold defaults are derived from the score distribution (configurable). |


### Labeling

| Module | Responsibility |
|---|---|
| `labeling/selector.py` | Selects a stratified labeling set from the Fellegi-Sunter classified pairs: ~30% from high-confidence matches (highest scores), ~30% from high-confidence non-matches (lowest scores), ~40% from uncertain pairs (spread across the score range). When a bucket has fewer items than its quota, the shortfall redistributes proportionally. Default set size is 45 pairs. |
| `labeling/store.py` | SQLite-backed persistence for labels. Each label is a `LabelingSetEntry` row linked to a `CandidatePair`. Labels survive page refreshes and server restarts. Supports both Phase 1 initial labeling and Phase 3 review labels (distinguished by the `is_review` flag). |


### Supervised Classification (Phase 2)

| Module | Responsibility |
|---|---|
| `supervised/model.py` | Trains a LightGBM binary classifier (match=1, non-match=0) on the labeled pairs represented as feature vectors. Handles mixed feature types (continuous + boolean) natively. Stores model artifacts, hyperparameters, and performance metrics (accuracy, precision, recall, F1, Brier score) on the `TrainedModel` row. Predictions produce calibrated match probabilities for all candidate pairs. |
| `supervised/calibration.py` | Optional isotonic regression calibration. Isotonic regression is chosen over Platt scaling because record linkage score distributions tend to be non-sigmoidal — clusters at the extremes with a sparse middle — and isotonic regression is non-parametric. Applied when the Brier score suggests miscalibration. |
| `supervised/importance.py` | Extracts and formats feature importance scores from the trained LightGBM model. Reports which comparison features are most predictive for the specific dataset. |


### Resolution

| Module | Responsibility |
|---|---|
| `resolution/clustering.py` | Builds an undirected graph using networkx where nodes are record indices and edges are confirmed matches. Finds connected components — each component is a duplicate cluster. Only pairs with `final_classification == "match"` become edges. Clusters are numbered starting from 1 and sorted by size descending. |
| `resolution/conflict_detection.py` | Detects transitive conflicts within clusters: if A matches B and A matches C, but B and C were classified as non-matches, the cluster is flagged with `has_conflict=True` and conflict details are recorded for manual review. |
| `resolution/golden_record.py` | Generates a merged "golden" record for each cluster using one of four strategies: `most_complete` (longest non-null value), `most_recent` (last record by ordering), `most_frequent` (mode value), or `primary_source` (preferred source index, with fallback to most_complete). Field-level user overrides are stored in `golden_overrides`. |


### Export

| Module | Output |
|---|---|
| `export/csv_export.py` | Deduplicated dataset (golden records only with cluster IDs) and full dataset (original records with `cluster_id` and `is_duplicate` columns appended). |
| `export/model_export.py` | Serialized LightGBM model + feature configuration, reusable on future data from the same source. |
| `export/report.py` | Match report CSV — all compared pairs with feature vectors, Fellegi-Sunter scores, model probabilities, classifications, and human review decisions. |
| `export/audit.py` | Audit summary with statistics, methodology, configuration, labeling set composition, model performance metrics, and review decision log. |


### API Layer

FastAPI application in `api/app.py` with routes organized by concern:

| Route module | Endpoints |
|---|---|
| `routes/datasets.py` | `POST /datasets/upload`, `POST /datasets/connect`, `GET /datasets/{id}/profile` |
| `routes/matching.py` | `POST /datasets/{id}/configure`, `POST /datasets/{id}/run`, `GET /datasets/{id}/status`, `GET /datasets/{id}/results` |
| `routes/labeling.py` | `GET /datasets/{id}/labeling-set`, `POST /datasets/{id}/labels` |
| `routes/training.py` | `POST /datasets/{id}/train`, `POST /datasets/{id}/retrain` |
| `routes/review.py` | `GET /datasets/{id}/review`, `POST /datasets/{id}/review` |
| `routes/golden.py` | `GET /datasets/{id}/golden`, `PUT /datasets/{id}/golden/{cid}` |
| `routes/export.py` | `GET /datasets/{id}/export/{type}` |

Request/response schemas are defined in `api/schemas.py` using Pydantic models.


## Database Schema

SQLAlchemy models in `models.py`, backed by SQLite (aiosqlite) or PostgreSQL (asyncpg).

| Table | Purpose | Key columns |
|---|---|---|
| `datasets` | Uploaded file metadata, mode (dedup/crossmatch), row counts, optional secondary file for cross-matching, column mapping. | `id`, `name`, `filename`, `filepath`, `mode`, `row_count`, `was_sampled` |
| `column_profiles` | Per-column profiling results. | `dataset_id`, `column_name`, `semantic_type`, `null_count`, `unique_count`, `avg_length`, `sample_values`, `is_secondary` |
| `match_configs` | Column comparison configs and blocking rules as JSON. | `dataset_id`, `column_configs`, `blocking_rules` |
| `candidate_pairs` | One row per candidate pair. Stores the full feature vector, Fellegi-Sunter score/classification, model probability/classification, final classification, and cluster assignment. | `dataset_id`, `record_a_idx`, `record_b_idx`, `features`, `fs_score`, `model_probability`, `final_classification`, `cluster_id` |
| `labeling_set_entries` | Labeling set membership and user decisions. Tracks source bucket (high-confidence match/non-match/uncertain) and whether the entry is from Phase 1 initial labeling or Phase 3 review. | `dataset_id`, `pair_id`, `source`, `decision`, `is_review` |
| `trained_models` | Serialized model path, version number, feature names, feature importances, hyperparameters, and performance metrics. | `dataset_id`, `version`, `model_path`, `training_size`, `accuracy`, `precision`, `recall`, `f1_score`, `brier_score` |
| `clusters` | Duplicate clusters with record indices, size, conflict flag, and golden record values (both suggested and user-overridden). | `dataset_id`, `cluster_label`, `record_indices`, `size`, `has_conflict`, `golden_record`, `golden_overrides` |
| `processing_status` | Current pipeline phase, progress percentage, status message, error text, and blocking/comparison statistics. | `dataset_id`, `phase`, `progress`, `message`, `total_pairs`, `candidate_pairs` |


## Frontend Architecture

React 18 SPA built with Vite and TypeScript. UI components use Tailwind CSS and shadcn/ui.

**State management**: Zustand store (`hooks/useAppStore.ts`) holds global application state — dataset ID, current workflow step, processing status, training results, and results summary. Phase-specific hooks (`useDataset`, `useMatchConfig`, `useLabeling`, `useResults`, `useReview`) manage local state for each workflow step.

**Workflow steps** (rendered by `StepIndicator`):

1. **Upload** — `FileUpload` (drag-and-drop CSV/Excel, one or two files), `ModeSelector`, `DataPreview`, `ColumnProfile`
2. **Configure** — `MatchConfig`, `ColumnSelector`, `MethodSelector`, `BlockingConfig`
3. **Processing** — `ProgressView` (real-time status polling)
4. **Labeling** — `LabelingIntro`, `LabelingProgress`, `ReviewQueue` + `PairComparison` + `FieldSimilarity` (keyboard shortcuts: S=same, D=different, right arrow=skip)
5. **Results** — `ResultsSummary`, `ScoreDistribution`, `FeatureImportance`, `ModelComparison`, `ThresholdControls`
6. **Review** — `ReviewQueue` reused with `PhaseIndicator` showing Phase 3 context
7. **Clusters** — `ClusterList`, `ClusterDetail`
8. **Golden Records** — `GoldenRecordEditor`, `FieldSelector`
9. **Export** — `ExportPanel`

**Charts**: Recharts for score distribution histograms, feature importance bar charts, and model improvement tracking.

**API client**: `services/api.ts` wraps all backend endpoints with typed request/response functions.
