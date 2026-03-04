# Methodology

## The Two-Phase Approach

Neither probabilistic models nor supervised classifiers handle the full record linkage problem well on their own. MatchCraft combines them in sequence, using each where it is strongest.

**Fellegi-Sunter** (Phase 1) is an unsupervised probabilistic model. It needs no labeled data — it estimates agreement/disagreement probabilities directly from the candidate pairs using the EM algorithm. This makes it the right tool for the cold start: when you have a new dataset and no labels, Fellegi-Sunter can rank every pair by match likelihood immediately. Its weakness is the **field independence assumption** — it treats each column's comparison as statistically independent. In practice, "name matches AND city matches" is far more suspicious than either signal alone, but Fellegi-Sunter scores them as a simple sum.

**LightGBM** (Phase 2) is a supervised gradient-boosted classifier. It captures field interactions, uses multiple features per column, and learns the specific patterns of duplication in your data. But it needs labeled training examples to learn from — and getting those labels requires knowing which pairs are worth looking at.

**The hybrid**: Fellegi-Sunter runs first and produces an intelligent ranking. From that ranking, the system selects a stratified labeling set (clear matches, clear non-matches, borderline cases). The user labels 30-60 pairs in 5-10 minutes. LightGBM trains on the rich comparison feature vectors and takes over classification. Each subsequent round of review and retraining improves the model further.


## Fellegi-Sunter Probabilistic Model

The classical model (Fellegi & Sunter, 1969) is built on two conditional probabilities per comparison field:

- **m-probability** (m_j): P(field j agrees | the pair is a true match). High for fields that reliably agree when records represent the same entity — email addresses, for instance, almost always match.
- **u-probability** (u_j): P(field j agrees by chance | the pair is NOT a match). Driven by value frequency: common values like "Smith" or "New York" agree by chance more often than rare values like "Xylander" or "Walla Walla."

For each pair, fields that agree contribute a weight of log2(m_j / u_j). Fields that disagree contribute log2((1 - m_j) / (1 - u_j)). The composite score is the sum across all fields.

Informally: a rare name match contributes a large positive weight (low u, so m/u is large), while a common city match contributes a smaller positive weight (high u, so m/u is modest). Disagreement on a reliable field (high m) contributes a large negative weight.


### EM Estimation

Since we do not know which pairs are true matches upfront, we estimate m and u probabilities using the Expectation-Maximization algorithm.

**Setup**: Continuous similarity features (e.g., Jaro-Winkler scores) are discretized into agree/disagree at a configurable threshold (default 0.85). Features that represent missing-value flags or cross-field aggregates are excluded from EM.

**Initialization**: The match prior p is set to a small value (default 0.05, reflecting the expectation that most candidate pairs are non-matches). Initial m values are set high (0.9), initial u values are set low (0.1).

**E-step**: For each pair, compute the posterior probability of being a match using Bayes' rule:

```
P(match | agreement pattern) = p * product(m_j or 1-m_j) / [p * product(m_j or 1-m_j) + (1-p) * product(u_j or 1-u_j)]
```

**M-step**: Re-estimate parameters from the posteriors:

```
m_j = sum(posterior * agree_j) / sum(posterior)
u_j = sum((1-posterior) * agree_j) / sum(1-posterior)
p   = mean(posterior)
```

**Convergence**: Iterate until the change in log-likelihood falls below a threshold (default 1e-6) or a maximum iteration count is reached (default 100).


### Threshold Classification

After scoring, pairs are classified into three buckets based on their composite score:

- **Match**: score above the upper threshold (high confidence the pair represents the same entity).
- **Non-match**: score below the lower threshold (high confidence the pair represents different entities).
- **Uncertain**: score between the thresholds (requires human judgment).

The thresholds are derived from the score distribution. The uncertain zone is where the model's independence assumption is most likely to produce errors — and it is precisely these pairs where the supervised model adds the most value.


## Smart Labeling Set Selection

The labeling set is not a random sample, and it is not just the most uncertain pairs. It is a stratified selection designed to give the supervised model the best training signal with the minimum number of labels.

**Composition** (default 45 pairs):
- **~30% from high-confidence matches** (top Fellegi-Sunter scores): these are mostly true positives. They anchor the model's understanding of what a match looks like — high similarity across multiple fields, consistent patterns.
- **~30% from high-confidence non-matches** (bottom scores): these are mostly true negatives. They anchor the other end — what clearly different entities look like.
- **~40% from uncertain pairs** (middle scores, spread across the range): these are the borderline cases where the user's labels are most informative. They teach the model where the decision boundary lives.

**Why include clear examples**: A supervised model trained only on borderline cases has no sense of scale. It has never seen a confident match or a confident non-match, so it cannot learn the full dynamic range of the feature space. The clear examples from both ends are necessary for generalization.

**Redistribution**: When a bucket has fewer items than its quota (e.g., only 8 uncertain pairs available for a 18-pair quota), the shortfall is redistributed proportionally to the other two buckets.


## Supervised Classification (LightGBM)

### Why LightGBM

- **Fast training**: small labeled sets (30-60 examples) train in under a second, enabling rapid iteration.
- **Mixed feature types**: handles continuous similarity scores (Jaro-Winkler, Levenshtein) and boolean flags (exact match, contains, phonetic match) natively without encoding.
- **Feature interactions**: gradient-boosted trees naturally capture that "name match AND city match" is more predictive than the sum of each feature's individual contribution — the core limitation of Fellegi-Sunter.
- **Robust to missing features**: the `_either_missing` boolean flags per column let the model learn patterns around missing data (e.g., one record has email but no phone, the other has phone but no email — this may still be a match).
- **Well-calibrated probabilities**: LightGBM generally produces probabilities that correspond well to true match rates. When calibration drifts, isotonic regression is applied.


### Training and Prediction

The model trains on labeled pairs represented as feature vectors from the comparison feature engineering step. Each pair becomes a row with 30-50 features (depending on the number of columns and methods configured). The label is binary: 1 for same entity, 0 for different.

After training, the model scores **all** candidate pairs — not just the labeled ones — producing a match probability for each. Pairs are classified using configurable upper and lower thresholds:

- P(match) > upper threshold: **Match**
- P(match) < lower threshold: **Non-match**
- Between thresholds: **Possible match** (flagged for human review)


### Probability Calibration

Isotonic regression is used when the Brier score suggests miscalibration. It is preferred over Platt scaling because record linkage score distributions tend to be non-sigmoidal — there are typically clusters at both extremes with a sparse uncertain middle. Isotonic regression is non-parametric and adapts to this shape without assuming a logistic curve.


### Iterative Refinement

After Phase 2, the user reviews remaining uncertain pairs. Each review decision (same/different) is added to the training set. Clicking "Retrain" re-trains the model with the expanded label set, producing updated probabilities and typically a sharper bimodal distribution (clearer separation between matches and non-matches). The uncertain set shrinks with each round. The user can iterate as many rounds as they want or accept the results at any point.


## Comparison Feature Engineering

The core principle: **multiple similarity measures per field become features, not heuristics**. Rather than computing a single similarity score per column and picking an arbitrary threshold, the system generates a rich feature vector that lets the supervised model learn which signals matter and how they interact.


### Features by Semantic Type

**Person/company name**:
`jaro_winkler` (0-1, good for short strings), `levenshtein_norm` (0-1, normalized edit distance), `cosine_ngram` (0-1, character n-gram overlap — good for longer strings), `exact` (boolean after lowercasing/trimming), `contains` (boolean, catches "Robert" vs "Rob"), `startswith` (boolean, catches "J." vs "John"), `soundex_match` (boolean, phonetic), `metaphone_match` (boolean, phonetic), `length_diff` (int), `either_missing` (boolean).

**Address**:
`jaro_winkler` (0-1), `normalized_exact` (boolean after abbreviation normalization: Street/St, Avenue/Ave), `token_overlap` (0-1, Jaccard similarity of word tokens), `contains` (boolean), `either_missing` (boolean).

**Email**:
`exact` (boolean), `domain_match` (boolean, same @domain), `local_jaro_winkler` (0-1, similarity of the part before @), `either_missing` (boolean).

**Phone**:
`exact_digits` (boolean after stripping formatting), `digit_overlap` (0-1), `transposed` (boolean, same digits in different order), `either_missing` (boolean).

**Date**:
`exact` (boolean), `diff_days` (int, absolute difference), `within_tolerance` (boolean, configurable window), `either_missing` (boolean).

**Numeric**:
`abs_diff` (float), `rel_diff` (float), `transposed` (boolean), `exact` (boolean), `either_missing` (boolean).


### Cross-Field Features

Computed automatically across all compared columns:
- `num_fields_exact_match` (int): how many fields agree exactly.
- `num_fields_missing` (int): how many fields have at least one null.
- `any_field_exact` (boolean): at least one field is an exact match.
- `all_fields_above_threshold` (boolean): all similarity scores above 0.7.


### Missing Value Handling

When either record has a null or empty value for a column, the similarity features for that column are set to sentinel values and the `_either_missing` flag is set to `True`. The supervised model learns how to weight missingness — in some datasets, missing fields are common among true matches (e.g., one record was entered with email but no phone, and re-entered later with phone but no email).


## Blocking Strategies

Without blocking, comparing all pairs in a 5,000-row dataset requires ~12.5 million comparisons. With blocking, the candidate space is reduced to tens of thousands.

### Methods

| Method | How it works | Good for |
|---|---|---|
| `first_n_chars` | Groups records sharing the first N characters (default 3) of a column value, after lowercasing. | Last names, company names, cities. |
| `exact` | Groups records with identical values in a column. | ZIP codes, email domains, state codes. |
| `phonetic` | Groups records whose first word has the same Soundex code. | Names with phonetic variations (Smith/Smyth, Catherine/Katherine). |

### Union Approach

Multiple blocking rules are combined via union: a pair is a candidate if it shares **any** blocking key from **any** rule. This ensures that pairs detectable by different signals (same last name prefix OR same ZIP code OR same phone prefix) are all included.

### Statistics

The blocking engine reports:
- Total possible pairs (n*(n-1)/2 for dedup, n*m for cross-match).
- Candidate pairs generated.
- Reduction ratio (1 - candidate/total).
- Pair counts per rule.

If the candidate set exceeds a configurable cap (default 100,000 pairs), the system warns the user and suggests tighter blocking rules.


## Graph-Based Clustering

Matching is transitive. If record A matches record B, and record B matches record C, then A, B, and C are all the same entity — even if A and C were never directly compared (they may have landed in different blocking groups).

The clustering step builds an undirected graph with networkx:
- **Nodes**: record indices.
- **Edges**: pairs with `final_classification == "match"` (confirmed by the model and/or human review).
- **Clusters**: connected components of the graph. Each component is a group of records representing the same entity.

Clusters are numbered starting from 1 and sorted by size descending.

### Conflict Detection

Transitive closure can surface contradictions. If A matches B and A matches C, they all end up in the same cluster — but what if B and C were explicitly classified as non-matches?

The conflict detector identifies these cases: within each cluster, it checks all pairs for non-match classifications. Conflicting clusters are flagged with `has_conflict=True` and a description of the conflicting pair for manual resolution.


## Golden Record Generation

For each duplicate cluster, the system suggests a single merged record — the "golden" record — by selecting the best value for each field.

### Strategies

| Strategy | Selection rule | Use case |
|---|---|---|
| `most_complete` | Longest non-null value per field. Maximizes information content. | General-purpose default. |
| `most_recent` | Value from the last record in the list (caller orders by recency). Falls back to `most_complete` when all values are null. | When the most recent entry is likely the most accurate. |
| `most_frequent` | Value that appears most often across the cluster. Ties broken by first occurrence. | When consensus across records indicates accuracy. |
| `primary_source` | Value from a designated record index (typically the more trusted source in cross-matching). Falls back to `most_complete` when the primary value is null. | Cross-matching where one source is authoritative. |

The strategy is configurable per dataset. The user can override any field in any golden record — overrides are stored separately in `golden_overrides` so the original suggestions remain available.
