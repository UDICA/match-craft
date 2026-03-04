# MatchCraft

**Find the duplicates your database doesn't know it has.**

Your CRM has duplicates. Your vendor list has duplicates. Every database that has been touched by humans has duplicates — and exact matching only catches the obvious ones. MatchCraft finds the rest.

"John Smith" and "Jon Smyth" at the same address. "ABC Corp" and "A.B.C. Corporation" with the same phone number. One customer with three records because someone re-entered them with a typo, a nickname, and a different phone format. Sales is calling the same person twice, marketing is counting the same customer three times, and nobody trusts the numbers.

MatchCraft is a record deduplication and entity resolution tool that combines two approaches: an unsupervised probabilistic model for cold start, and a supervised classifier that learns from your data. Upload a messy dataset (or two datasets you need to match), label a small batch of pairs, and get back a clean, deduplicated result — with a full audit trail.

---

## What MatchCraft Does

MatchCraft uses a **two-phase hybrid approach**:

**Phase 1 — Fellegi-Sunter (unsupervised, no labels needed):**
The classical probabilistic record linkage model scores every candidate pair using the statistical properties of your data. It estimates how likely each field agreement is under a true match vs. a coincidence, then ranks all pairs. From that ranking, MatchCraft selects a **smart labeling set** — a mix of clear matches, clear non-matches, and borderline cases — designed to give the supervised model the best possible training data with minimal user effort.

**Phase 2 — LightGBM (supervised, learns from your labels):**
After you label 30–60 pairs (typically 5–10 minutes), a LightGBM binary classifier trains on rich comparison features: multiple similarity measures per field, phonetic flags, containment checks, cross-field aggregates. Unlike Fellegi-Sunter, the supervised model captures **field interactions** — "name matches AND city matches" is far more suspicious than either signal alone. The model gets smarter with every pair you review.

**The review UI** is where you spend your time: side-by-side record comparison with color-coded field similarity (green = agree, yellow = partial, red = disagree, gray = missing), per-field similarity detail, keyboard shortcuts for fast labeling, and a clear progress indicator.

---

## Quick Start

```bash
git clone https://github.com/your-org/match-craft.git
cd match-craft
docker-compose up
```

Open [http://localhost:3000](http://localhost:3000). A sample CRM dataset with ~150 seeded duplicate pairs is included — click **Load Demo Data**, then **Start Matching**, label the initial set, train the model, review uncertain pairs, and export. No API keys needed — this is pure data processing, no LLM.

---

## Walkthrough

A step-by-step run through the sample CRM data.

### 1. Upload

Upload `crm_messy.csv` (or click **Load Demo Data**). The system accepts CSV and Excel files. For deduplication within a single dataset, upload one file. For cross-matching between two sources, upload two.

**Size limit:** 5,000 rows per dataset. If a file exceeds this, the system offers to take a random sample.

### 2. Column Profiling

MatchCraft profiles every column and detects its semantic type: person name, company name, email, phone, street address, city, postal code, date, numeric ID, or free text. Detection uses pattern matching, value distributions, and column name heuristics.

The detected types drive default similarity method selection. You can override any detection.

### 3. Match Configuration

Select which columns to compare, which similarity methods to apply per column (multiple methods per column — each becomes a feature for the supervised model), and which blocking rules to use.

Smart defaults are provided based on detected column types. Accept them or customize.

### 4. Phase 1 — Blocking + Fellegi-Sunter

The system runs automatically:

1. **Blocking** reduces the comparison space. For 2,000 records, that is ~2M potential pairs. Blocking rules (e.g., same first 2 characters of last name + same city) reduce this to a manageable candidate set. Statistics are reported: *"Blocking reduced 2.0M potential comparisons to 28,400 candidate pairs using 3 blocking rules."*

2. **Feature engineering** computes ~40 comparison features per candidate pair (Jaro-Winkler, Levenshtein, phonetic matches, containment flags, cross-field aggregates — see [Feature Engineering](#feature-engineering) below).

3. **Fellegi-Sunter scoring** estimates m/u probabilities via EM and scores all pairs.

4. **Labeling set selection** picks 45 pairs from three strata:
   - ~30% from top scores (likely matches — confirm or reject)
   - ~30% from bottom scores (likely non-matches — confirm or reject)
   - ~40% from the middle (uncertain — where your labels are most informative)

### 5. Labeling

The review UI presents each pair side-by-side. Fields are color-coded by similarity. Per-field detail shows all computed metrics (Jaro-Winkler score, phonetic match, containment flag, etc.). Keyboard shortcuts: **S** = Same Entity, **D** = Different Entities, right arrow = Skip.

Label all 45 pairs. Takes about 8 minutes.

### 6. Phase 2 — Supervised Model

Click **Train Model**. LightGBM trains on your labeled pairs and scores all candidate pairs:

- **Confident matches** (probability above upper threshold)
- **Confident non-matches** (probability below lower threshold)
- **Uncertain pairs** (probability between thresholds — needs review)

Results summary: *"Supervised model trained on 45 labeled pairs. Found 132 confident matches, 18 uncertain pairs remaining."*

The feature importance chart shows which comparison features the model found most predictive. The score distribution is sharper and more bimodal than Fellegi-Sunter's — the supervised model is more discriminating.

### 7. Iterative Refinement (Phase 3)

Review the remaining uncertain pairs. Label them, click **Retrain**. The model improves — uncertain pairs drop. Repeat until you are satisfied.

*"After 2 rounds of review, uncertain pairs reduced from 18 to 3."*

### 8. Clustering & Golden Records

Confirmed matches form clusters via transitive closure (if A matches B and B matches C, all three merge). Conflicts are detected and flagged.

For each cluster, MatchCraft suggests a **golden record** — the best merged version. You see all source records side-by-side and can click any field value to select it as the golden record value.

### 9. Export

- **Deduplicated dataset** (CSV): golden records with cluster IDs
- **Full dataset** (CSV): original records with `cluster_id` and `is_duplicate` columns
- **Match report** (CSV): all pairs with feature vectors, scores, classifications, review decisions
- **Model artifacts**: trained LightGBM model + feature config (reusable on future data)
- **Audit summary**: statistics, methodology, configuration, decisions — full compliance trail

---

## Cross-Matching Mode

Upload two files (e.g., `vendor_list_a.csv` and `vendor_list_b.csv`). Map columns between the two sources (vendor_name to company, vendor_phone to contact_phone). Configure matching as usual. The system compares records across datasets — never within the same dataset.

Results show which entities appear in both sources, with source indicators. Golden records can prefer values from the more trusted source.

---

## How the Matching Works

### Why Two Phases?

**Fellegi-Sunter** needs no labeled data. It scores pairs using field-level agreement probabilities estimated from the data. This makes it ideal for cold start. But it assumes each field comparison is **independent** — it cannot learn that "name matches AND city matches" is more suspicious than the sum of individual signals.

**LightGBM** captures interactions, uses multiple features per field, and learns patterns specific to your data. But it needs labeled examples.

The hybrid combines them:

1. Fellegi-Sunter runs unsupervised and produces an initial ranking
2. From that ranking, a **stratified labeling set** is selected — clear matches, clear non-matches, and borderline cases
3. The user labels 30–60 pairs (5–10 minutes)
4. LightGBM trains on rich comparison features and takes over
5. The user reviews remaining uncertain pairs; the model retrains iteratively

### Why the Labeling Set Includes Clear Examples

A model trained only on borderline cases has no idea what a confident match or confident non-match looks like. The clear examples anchor the model; the uncertain cases teach it to discriminate in the hard zone.

### Fellegi-Sunter Scoring (Simplified)

For each field, the model computes:
- **m-probability**: P(agreement | true match) — estimated via EM
- **u-probability**: P(agreement | non-match) — estimated from value frequencies
- **Match weight**: log2(m/u) when fields agree, log2((1-m)/(1-u)) when they disagree

The composite score is the sum of match weights across all fields.

Example: "John" vs "Jon" (Jaro-Winkler = 0.93) with m=0.90, u=0.02 gives weight +5.49. "Smith" vs "Smith" (exact) with m=0.95, u=0.008 gives weight +6.89. A rare phone match adds +9.64. The pair scores 24.64 — a strong match signal.

### What LightGBM Adds

- **Field interactions**: "name + city" together is more predictive than either alone
- **Multiple features per field**: not one score, but Jaro-Winkler, contains, startswith, phonetic, length difference, missing flags — the model learns which matter
- **Data-specific weights**: learned from your duplication patterns, not population statistics
- **Missing value handling**: `_either_missing` features let the model learn that missing values in certain fields are common among true matches

---

## Feature Engineering

For each candidate pair, MatchCraft computes a rich feature vector. Multiple features per field give the supervised model far more signal than a single similarity score.

### Name Fields

| Feature | Type | Description |
|---------|------|-------------|
| `jaro_winkler` | float 0–1 | Jaro-Winkler similarity (tuned for short strings) |
| `levenshtein_norm` | float 0–1 | Normalized Levenshtein distance |
| `exact` | bool | Exact match after lowercasing/trimming |
| `contains` | bool | One value contains the other ("Robert" vs "Rob") |
| `startswith` | bool | One value starts with the other ("J." vs "John") |
| `soundex_match` | bool | Soundex codes match ("Smith" vs "Smyth") |
| `metaphone_match` | bool | Metaphone codes match |
| `length_diff` | int | Absolute length difference |
| `either_missing` | bool | One or both values null/empty |

### Address Fields

| Feature | Type | Description |
|---------|------|-------------|
| `jaro_winkler` | float 0–1 | Jaro-Winkler on raw values |
| `normalized_exact` | bool | Exact match after normalization (St/Street, Ave/Avenue) |
| `contains` | bool | One value contains the other |
| `token_overlap` | float 0–1 | Jaccard similarity of word tokens |
| `either_missing` | bool | One or both values null/empty |

### Email Fields

| Feature | Type | Description |
|---------|------|-------------|
| `exact` | bool | Exact email match |
| `domain_match` | bool | Same domain (both @gmail.com) |
| `local_jaro_winkler` | float 0–1 | Similarity of local part (before @) |
| `either_missing` | bool | One or both values null/empty |

### Phone Fields

| Feature | Type | Description |
|---------|------|-------------|
| `exact_digits` | bool | Same digits after stripping formatting |
| `digit_overlap` | float 0–1 | Proportion of matching digits |
| `transposed` | bool | Same digits in different order |
| `either_missing` | bool | One or both values null/empty |

### Date Fields

| Feature | Type | Description |
|---------|------|-------------|
| `exact` | bool | Same date |
| `diff_days` | int | Absolute difference in days |
| `within_tolerance` | bool | Within configurable tolerance window |
| `either_missing` | bool | One or both values null/empty |

### Cross-Field Features

| Feature | Type | Description |
|---------|------|-------------|
| `num_fields_exact_match` | int | How many fields agree exactly |
| `num_fields_missing` | int | How many fields have at least one null |
| `any_field_exact` | bool | At least one field is an exact match |
| `all_fields_above_threshold` | bool | All similarity scores above 0.7 |

---

## Configuration Guide

### Blocking Rules

Blocking prevents O(n^2) comparisons by grouping records on coarse keys. Only records sharing a blocking key are compared.

Defaults are based on detected column types. Common rules:
- Same first 2 characters of last name + same city
- Same email domain
- Same ZIP code prefix
- Same first 3 digits of phone number

Multiple blocking rules are combined via **union** — a pair is a candidate if it shares ANY blocking key.

If blocking produces too many candidates, the system warns and suggests tighter rules. If it produces too few, duplicates may be missed — loosen the rules.

### Similarity Methods

Each column can have multiple similarity methods enabled. Each method becomes a feature for the supervised model. Defaults are set by detected column type:

- **Person name**: Jaro-Winkler + Soundex + contains + exact
- **Company name**: Jaro-Winkler + cosine n-gram + exact
- **Email**: exact + domain match + local part similarity
- **Phone**: exact digits + digit overlap + transposition check
- **Address**: Jaro-Winkler + normalized exact + token overlap
- **Date**: exact + day difference + tolerance window

### Thresholds

After Phase 2, adjust the upper and lower probability thresholds in the UI to see classification changes in real time:
- **Upper threshold** (default 0.85): pairs above this are confident matches
- **Lower threshold** (default 0.15): pairs below this are confident non-matches
- Pairs between thresholds are uncertain — review them manually

---

## Sample Data

### crm_messy.csv (Deduplication Mode)

~2,150 synthetic customer records with ~150 deliberately seeded duplicate pairs.

**Columns:** `first_name`, `last_name`, `email`, `phone`, `street_address`, `city`, `state`, `zip_code`, `company`, `signup_date`

**Duplicate types seeded:**
- Simple typos: 1–2 character differences ("Jonh" for "John")
- Name variations: nicknames ("Bob" for "Robert"), abbreviated first names ("J." for "James")
- Phonetic equivalents: "Smith" vs "Smyth", "Catherine" vs "Katherine"
- Address format differences: "Street" vs "St", "Avenue" vs "Ave", unit number variations
- Phone formatting: "555-1234" vs "5551234", transposed digits
- Company name variations: "ABC Corp" vs "ABC Corporation" vs "A.B.C. Corp."
- Missing fields: one record has email, the other has phone, but not both
- Date shifts: re-entered records with slightly different signup dates
- Compound duplicates: multiple fields differ, but the overall pattern is clearly the same entity

### vendor_list_a.csv + vendor_list_b.csv (Cross-Matching Mode)

Two vendor lists from different systems with ~200 overlapping vendors:
- `vendor_list_a.csv`: 800 rows, cleaner data
- `vendor_list_b.csv`: 600 rows, more missing fields, different column names

Column mapping is required before matching (vendor_name to company, vendor_phone to contact_phone).

### Regenerating Sample Data

```bash
cd sample-data
python generate_sample_data.py
```

The generator script accepts parameters for duplication rate and error types.

---

## API Reference

All endpoints are prefixed with `/api/v1`.

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/datasets/upload` | Upload CSV/Excel file(s) |
| `POST` | `/datasets/connect` | Connect to a database table (read-only) |
| `GET` | `/datasets/{id}/profile` | Column profiles and type detection |
| `POST` | `/datasets/{id}/configure` | Set match configuration (columns, methods, blocking) |
| `POST` | `/datasets/{id}/run` | Start Phase 1 (blocking, features, Fellegi-Sunter, labeling set) |
| `GET` | `/datasets/{id}/status` | Processing status and progress |
| `GET` | `/datasets/{id}/labeling-set` | Get the curated labeling set for review |
| `POST` | `/datasets/{id}/labels` | Submit labels (same/different) for reviewed pairs |
| `POST` | `/datasets/{id}/train` | Train supervised model on labeled pairs (Phase 2) |
| `GET` | `/datasets/{id}/results` | Results summary (counts, distributions, feature importance) |
| `GET` | `/datasets/{id}/review` | Get uncertain pairs for review (Phase 3) |
| `POST` | `/datasets/{id}/review` | Submit review decisions for uncertain pairs |
| `POST` | `/datasets/{id}/retrain` | Retrain model with additional labels |
| `GET` | `/datasets/{id}/clusters` | List of duplicate clusters |
| `GET` | `/datasets/{id}/golden` | Golden record suggestions per cluster |
| `PUT` | `/datasets/{id}/golden/{cid}` | Override golden record fields for a cluster |
| `GET` | `/datasets/{id}/export/{type}` | Export: `deduplicated`, `full`, `report`, `model`, `audit` |

---

## Architecture

```
                         MatchCraft Pipeline
                         ==================

  Upload          Profile         Configure        Block
  ------          -------         ---------        -----
  CSV/Excel  -->  Detect     -->  Columns,    -->  Reduce candidate
  or DB read      column          methods,         pairs using
                  types           blocking rules   coarse keys

       |               |               |               |
       v               v               v               v

  Feature Eng.    Phase 1          Label           Phase 2
  ------------    -------          -----           -------
  Compute ~40     Fellegi-Sunter   User labels     LightGBM trains
  comparison      scores all       30-60 pairs     on rich features,
  features/pair   candidate pairs  (5-10 min)      scores all pairs

       |               |               |               |
       v               v               v               v

  Review          Cluster          Golden Records   Export
  ------          -------          --------------   ------
  User reviews    Transitive       Merge strategy   Deduplicated CSV,
  uncertain       closure via      per cluster,     match report,
  pairs, retrain  graph components user overrides   model, audit trail
```

---

## Tech Stack

### Backend
- **Python 3.11+** — core language
- **FastAPI** + **uvicorn** — async API server
- **LightGBM** — supervised binary classifier
- **jellyfish** — Jaro-Winkler, Levenshtein, Soundex, Metaphone
- **thefuzz** — fuzzy string matching
- **pandas** + **numpy** — data processing
- **networkx** — graph-based clustering (connected components)
- **SQLAlchemy** + **aiosqlite** — application database (labels, configs, results)
- **pydantic** — request/response validation
- **pytest** — testing
- **ruff** — linting

### Frontend
- **React 19** + **TypeScript** — UI framework
- **Vite** — build tool
- **Tailwind CSS v4** + **shadcn/ui** — styling and components
- **Recharts** — score distributions, feature importance charts
- **TanStack Table** — data preview, cluster lists, review queues
- **react-dropzone** — file upload
- **zustand** — state management

### Infrastructure
- **Docker** + **docker-compose** — containerized backend and frontend

---

## Methodology

For a detailed explanation of the Fellegi-Sunter probabilistic model, the EM estimation procedure, the supervised classification approach, the comparison feature engineering, and the hybrid two-phase design, see [docs/methodology.md](docs/methodology.md).

---

## Contributing

Contributions are welcome. Please open an issue first to discuss what you would like to change.

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/your-feature`)
3. Commit your changes
4. Push to the branch and open a pull request

### Running Tests

```bash
# Backend
cd backend
pip install -e ".[dev]"
pytest

# Frontend
cd frontend
npm install
npm test
```

### Linting

```bash
# Backend
ruff check src/ tests/

# Frontend
npm run lint
```

---

## License

[MIT](LICENSE)
