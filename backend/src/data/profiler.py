import re
from dataclasses import dataclass, field
from enum import StrEnum

import pandas as pd


class SemanticType(StrEnum):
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


# Regex patterns for type detection
_EMAIL_RE = re.compile(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$")
_PHONE_RE = re.compile(r"^[\+]?[\d\s\-\.\(\)]{7,20}$")
_POSTAL_RE = re.compile(r"^(\d{5}(-\d{4})?|\d{4,6}|[A-Z]\d[A-Z]\s?\d[A-Z]\d)$")
_DATE_RE = re.compile(
    r"^(\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]\d{2,4}|\d{1,2}\s\w+\s\d{4})$"
)
_NUMERIC_ID_RE = re.compile(r"^\d+$")

# Column name heuristics — maps substrings to semantic types
_NAME_HINTS: dict[str, SemanticType] = {
    "first_name": SemanticType.PERSON_NAME,
    "last_name": SemanticType.PERSON_NAME,
    "firstname": SemanticType.PERSON_NAME,
    "lastname": SemanticType.PERSON_NAME,
    "given_name": SemanticType.PERSON_NAME,
    "surname": SemanticType.PERSON_NAME,
    "full_name": SemanticType.PERSON_NAME,
    "name": SemanticType.PERSON_NAME,
    "company": SemanticType.COMPANY_NAME,
    "organization": SemanticType.COMPANY_NAME,
    "org": SemanticType.COMPANY_NAME,
    "business": SemanticType.COMPANY_NAME,
    "vendor": SemanticType.COMPANY_NAME,
    "employer": SemanticType.COMPANY_NAME,
    "email": SemanticType.EMAIL,
    "e_mail": SemanticType.EMAIL,
    "phone": SemanticType.PHONE,
    "tel": SemanticType.PHONE,
    "mobile": SemanticType.PHONE,
    "fax": SemanticType.PHONE,
    "cell": SemanticType.PHONE,
    "address": SemanticType.STREET_ADDRESS,
    "street": SemanticType.STREET_ADDRESS,
    "addr": SemanticType.STREET_ADDRESS,
    "city": SemanticType.CITY,
    "town": SemanticType.CITY,
    "municipality": SemanticType.CITY,
    "state": SemanticType.STATE,
    "province": SemanticType.STATE,
    "region": SemanticType.STATE,
    "zip": SemanticType.POSTAL_CODE,
    "postal": SemanticType.POSTAL_CODE,
    "postcode": SemanticType.POSTAL_CODE,
    "zipcode": SemanticType.POSTAL_CODE,
    "date": SemanticType.DATE,
    "dob": SemanticType.DATE,
    "birth": SemanticType.DATE,
    "signup": SemanticType.DATE,
    "created": SemanticType.DATE,
    "updated": SemanticType.DATE,
}

# Default comparison methods per semantic type
DEFAULT_METHODS: dict[SemanticType, list[str]] = {
    SemanticType.PERSON_NAME: [
        "jaro_winkler", "levenshtein", "exact", "contains", "startswith",
        "soundex", "metaphone", "length_diff",
    ],
    SemanticType.COMPANY_NAME: [
        "jaro_winkler", "levenshtein", "exact", "contains", "token_overlap",
    ],
    SemanticType.EMAIL: ["email_exact", "email_domain", "email_local_jw"],
    SemanticType.PHONE: ["phone_exact_digits", "phone_digit_overlap", "phone_transposed"],
    SemanticType.STREET_ADDRESS: [
        "jaro_winkler", "address_normalized_exact", "contains", "token_overlap",
    ],
    SemanticType.CITY: ["jaro_winkler", "exact", "soundex"],
    SemanticType.STATE: ["exact"],
    SemanticType.POSTAL_CODE: ["exact", "startswith"],
    SemanticType.DATE: ["date_exact", "date_diff_days", "date_within_tolerance"],
    SemanticType.NUMERIC_ID: ["exact", "abs_diff"],
    SemanticType.FREE_TEXT: ["jaro_winkler", "cosine_ngram", "token_overlap"],
    SemanticType.CATEGORICAL: ["exact"],
    SemanticType.OTHER: ["jaro_winkler", "exact"],
}


# US state abbreviations for state detection
_US_STATES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
    "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
    "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
    "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
    "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
    "DC",
}


@dataclass
class ColumnProfileResult:
    column_name: str
    semantic_type: SemanticType
    null_count: int = 0
    unique_count: int = 0
    avg_length: float = 0.0
    sample_values: list[str] = field(default_factory=list)


def profile_columns(df: pd.DataFrame) -> list[ColumnProfileResult]:
    """Profile all columns in a dataframe and detect their semantic types."""
    results = []
    for col in df.columns:
        series = df[col]
        profile = _profile_single_column(str(col), series)
        results.append(profile)
    return results


def _profile_single_column(col_name: str, series: pd.Series) -> ColumnProfileResult:
    """Profile a single column: compute stats and detect semantic type."""
    non_null = series.dropna()
    str_values = non_null.astype(str).str.strip()
    non_empty = str_values[str_values != ""]

    null_count = len(series) - len(non_empty)
    unique_count = non_empty.nunique()
    avg_length = non_empty.str.len().mean() if len(non_empty) > 0 else 0.0

    # Sample up to 5 distinct non-empty values
    sample_values = non_empty.drop_duplicates().head(5).tolist()

    semantic_type = _detect_semantic_type(
        col_name, non_empty, unique_count, avg_length, len(series),
    )

    return ColumnProfileResult(
        column_name=col_name,
        semantic_type=semantic_type,
        null_count=null_count,
        unique_count=unique_count,
        avg_length=round(avg_length, 1),
        sample_values=sample_values,
    )


def _detect_semantic_type(
    col_name: str,
    values: pd.Series,
    unique_count: int,
    avg_length: float,
    total_rows: int,
) -> SemanticType:
    """Multi-stage detection: name heuristics, pattern matching, distribution, fallback."""
    if len(values) == 0:
        return SemanticType.OTHER

    # Stage 1: Column name heuristics (highest priority)
    name_lower = col_name.lower().replace(" ", "_")
    for hint, stype in _NAME_HINTS.items():
        if hint in name_lower:
            return stype

    # Stage 2: Pattern matching on a sample of values
    sample = values.head(min(100, len(values)))
    detected = _detect_by_patterns(sample)
    if detected is not None:
        return detected

    # Stage 3: Distribution analysis
    cardinality_ratio = unique_count / total_rows if total_rows > 0 else 0

    # Low cardinality with short values → categorical
    if cardinality_ratio < 0.05 and avg_length < 20:
        # Check if it looks like US states
        upper_vals = set(values.str.upper().head(50))
        if upper_vals.issubset(_US_STATES | {""}):
            return SemanticType.STATE
        return SemanticType.CATEGORICAL

    # High cardinality, moderate length → likely a name or text
    if cardinality_ratio > 0.5 and 3 < avg_length < 30:
        return SemanticType.PERSON_NAME

    # Long average length → free text
    if avg_length > 50:
        return SemanticType.FREE_TEXT

    return SemanticType.OTHER


def _detect_by_patterns(sample: pd.Series) -> SemanticType | None:
    """Try regex patterns on a sample. Return type if >60% of non-empty values match."""
    if len(sample) == 0:
        return None

    checks: list[tuple[re.Pattern, SemanticType]] = [
        (_EMAIL_RE, SemanticType.EMAIL),
        (_PHONE_RE, SemanticType.PHONE),
        (_POSTAL_RE, SemanticType.POSTAL_CODE),
        (_DATE_RE, SemanticType.DATE),
    ]

    for pattern, stype in checks:
        match_count = sample.str.match(pattern).sum()
        if match_count / len(sample) > 0.6:
            return stype

    # Check if all values are numeric IDs (digits only)
    numeric_count = sample.str.match(_NUMERIC_ID_RE).sum()
    if numeric_count / len(sample) > 0.8:
        return SemanticType.NUMERIC_ID

    return None
