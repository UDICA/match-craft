# Sample Data

Synthetic datasets for testing MatchCraft's deduplication and cross-matching pipelines.

## Files

### crm_messy.csv — Deduplication Mode

**~2,150 rows** of synthetic CRM customer records with **~150 deliberately seeded duplicate pairs**.

| Column | Description |
|---|---|
| `first_name` | Customer first name |
| `last_name` | Customer last name |
| `email` | Email address |
| `phone` | Phone number (multiple formats) |
| `street_address` | Street address |
| `city` | City |
| `state` | State (abbreviation or full name) |
| `zip_code` | ZIP code (5-digit or ZIP+4) |
| `signup_date` | Account creation date |
| `company` | Company/organization name |

#### Duplicate Types Seeded

- **Typos** — 1-2 character insertions, deletions, or substitutions in names
- **Nicknames** — "Robert" ↔ "Bob", "William" ↔ "Bill", "Jennifer" ↔ "Jenny", etc.
- **Phonetic equivalents** — Names that sound alike but are spelled differently
- **Phone format variations** — "555-1234" vs "(555) 1234" vs "555.1234"
- **Transposed digits** — Two adjacent digits swapped in phone numbers
- **Address abbreviations** — "Street" ↔ "St", "Avenue" ↔ "Ave", "Drive" ↔ "Dr"
- **Missing fields** — One record has email, the other has phone, but not both
- **State format differences** — "CA" vs "California"
- **ZIP+4 variations** — "90210" vs "90210-1234"
- **Company name variations** — "ABC Corp" vs "ABC Corporation" vs "A.B.C. Corp"
- **Date shifts** — Same person re-entered with a signup date off by a few days
- **City misspellings** — Minor typos in city names
- **Different email domains** — Same local part, different provider

### vendor_list_a.csv — Cross-Matching Mode (Source A)

**800 rows** of vendor records. Cleaner data quality. Acts as the "trusted" source.

| Column | Description |
|---|---|
| `vendor_name` | Company/vendor name |
| `contact_first` | Contact first name |
| `contact_last` | Contact last name |
| `vendor_email` | Contact email |
| `vendor_phone` | Contact phone |
| `address` | Street address |
| `city` | City |
| `state` | State abbreviation |
| `zip` | ZIP code |

### vendor_list_b.csv — Cross-Matching Mode (Source B)

**600 rows** of vendor records with **~200 overlapping with list A**. Lower data quality — more missing fields, name variations, and formatting differences.

| Column | Description |
|---|---|
| `company` | Company/vendor name |
| `first_name` | Contact first name |
| `last_name` | Contact last name |
| `email` | Contact email |
| `contact_phone` | Contact phone |
| `street` | Street address |
| `city` | City |
| `st` | State abbreviation |
| `postal_code` | ZIP code |

Note the **different column names** between the two vendor lists — this is intentional. Cross-matching requires column mapping before comparison.

## Regenerating the Data

```bash
python generate_sample_data.py --output-dir ./ --seed 42
```

Options:

| Flag | Default | Description |
|---|---|---|
| `--output-dir` | `./` | Directory for generated CSVs |
| `--seed` | `42` | Random seed for reproducibility |
| `--crm-records` | `2000` | Number of base CRM records |
| `--crm-duplicates` | `150` | Number of duplicate pairs to seed |

## Expected Results

When running MatchCraft against `crm_messy.csv`:

- Blocking should reduce ~2.3M potential comparisons to ~20,000-50,000 candidate pairs
- Fellegi-Sunter (Phase 1) should identify most of the 150 duplicate pairs with high scores
- After labeling ~45 pairs and training the supervised model (Phase 2), expect 120-140 confident matches
- Iterative review (Phase 3) should resolve remaining uncertain pairs
- Final output: ~2,000 unique records after merging duplicates
