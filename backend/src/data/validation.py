from dataclasses import dataclass, field

import pandas as pd

from src.config import settings


@dataclass
class ValidationResult:
    is_valid: bool = True
    row_count: int = 0
    column_count: int = 0
    exceeds_limit: bool = False
    original_row_count: int | None = None
    empty_columns: list[str] = field(default_factory=list)
    constant_columns: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def validate_dataframe(df: pd.DataFrame, max_rows: int | None = None) -> ValidationResult:
    """Validate a dataframe for use in matching. Reports issues but does not modify the data."""
    max_rows = max_rows or settings.max_rows
    result = ValidationResult(row_count=len(df), column_count=len(df.columns))

    if len(df) == 0:
        result.is_valid = False
        result.errors.append("Dataset is empty (0 rows)")
        return result

    if len(df.columns) == 0:
        result.is_valid = False
        result.errors.append("Dataset has no columns")
        return result

    if len(df.columns) < 2:
        result.warnings.append(
            "Dataset has only one column — matching requires at least two fields"
        )

    if len(df) > max_rows:
        result.exceeds_limit = True
        result.original_row_count = len(df)
        result.warnings.append(
            f"Dataset has {len(df):,} rows, exceeding the {max_rows:,} row limit. "
            "A random sample will be taken."
        )

    # Detect empty columns (all null/empty)
    for col in df.columns:
        non_null = df[col].dropna()
        if len(non_null) == 0:
            result.empty_columns.append(str(col))
        elif non_null.astype(str).str.strip().eq("").all():
            result.empty_columns.append(str(col))

    if result.empty_columns:
        result.warnings.append(
            f"Empty columns detected (all null/blank): {', '.join(result.empty_columns)}"
        )

    # Detect constant columns (single unique value)
    for col in df.columns:
        if col in result.empty_columns:
            continue
        nunique = df[col].dropna().nunique()
        if nunique <= 1:
            result.constant_columns.append(str(col))

    if result.constant_columns:
        result.warnings.append(
            f"Constant columns detected (single value): {', '.join(result.constant_columns)}"
        )

    # Check for duplicate column names
    dupes = df.columns[df.columns.duplicated()].tolist()
    if dupes:
        result.warnings.append(f"Duplicate column names found: {', '.join(str(d) for d in dupes)}")

    return result


def sample_dataframe(df: pd.DataFrame, max_rows: int | None = None, seed: int = 42) -> pd.DataFrame:
    """Take a random sample if the dataframe exceeds max_rows."""
    max_rows = max_rows or settings.max_rows
    if len(df) <= max_rows:
        return df
    return df.sample(n=max_rows, random_state=seed).reset_index(drop=True)
