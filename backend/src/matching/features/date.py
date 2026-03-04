"""Date comparison feature computers.

Date fields in operational databases are notoriously inconsistent: the same date
might appear as "2023-01-15", "01/15/2023", "January 15, 2023", or "15-Jan-23"
across different systems. Using dateutil.parser handles the vast majority of these
formats without requiring explicit format strings.

Three levels of comparison are provided:
- Exact match: same calendar date after parsing
- Absolute day difference: useful as a raw feature for the supervised model
- Tolerance window: a boolean flag for the common case of "same date within N days",
  which covers re-entry scenarios where a record was re-entered a day or two after
  the original (off-by-one errors, time-zone confusion, etc.)
"""

from __future__ import annotations

from datetime import date

from dateutil import parser as dateutil_parser

from src.matching.features.base import FeatureComputer, register

# Default tolerance for date_within_tolerance, in days.
_DEFAULT_TOLERANCE_DAYS: int = 3


def _parse_date(value: str | None) -> date | None:
    """Parse a date string using dateutil, returning None on failure.

    Uses dayfirst=False (US convention: MM/DD/YYYY) as the default disambiguation
    strategy when the format is ambiguous.
    """
    if not value:
        return None
    try:
        return dateutil_parser.parse(str(value).strip(), dayfirst=False).date()
    except (ValueError, OverflowError, TypeError):
        return None


@register("date_exact")
class DateExactComputer(FeatureComputer):
    """Exact match on parsed calendar date.

    Two values are considered an exact match if they parse to the same
    year-month-day, regardless of the string representation used in each record.
    """

    def feature_names(self, column: str) -> list[str]:
        """Return feature names produced for *column*."""
        return [f"{column}_date_exact", f"{column}_either_missing"]

    def compute(
        self,
        value_a: str | None,
        value_b: str | None,
        column: str,
    ) -> dict[str, float | int | bool | None]:
        """Compute date exact-match feature.

        Args:
            value_a: Date value from record A (any parseable format), or None.
            value_b: Date value from record B (any parseable format), or None.
            column: Column name used to prefix output feature keys.

        Returns:
            Dict with ``{column}_date_exact`` (bool or None) and
            ``{column}_either_missing`` (bool). None is returned when either
            value cannot be parsed.
        """
        date_a = _parse_date(value_a)
        date_b = _parse_date(value_b)
        missing = date_a is None or date_b is None
        if missing:
            return {
                f"{column}_date_exact": None,
                f"{column}_either_missing": True,
            }
        return {
            f"{column}_date_exact": date_a == date_b,
            f"{column}_either_missing": False,
        }


@register("date_diff_days")
class DateDiffDaysComputer(FeatureComputer):
    """Absolute difference in days between two parsed dates.

    Provides a continuous signal that the supervised model can use directly —
    a difference of 1 day is more suspicious than a difference of 365, and the
    model can learn the appropriate weight for the specific dataset.
    """

    def feature_names(self, column: str) -> list[str]:
        """Return feature names produced for *column*."""
        return [f"{column}_date_diff_days", f"{column}_either_missing"]

    def compute(
        self,
        value_a: str | None,
        value_b: str | None,
        column: str,
    ) -> dict[str, float | int | bool | None]:
        """Compute absolute day difference between two dates.

        Args:
            value_a: Date value from record A (any parseable format), or None.
            value_b: Date value from record B (any parseable format), or None.
            column: Column name used to prefix output feature keys.

        Returns:
            Dict with ``{column}_date_diff_days`` (int or None) and
            ``{column}_either_missing`` (bool). None is returned when either
            value cannot be parsed.
        """
        date_a = _parse_date(value_a)
        date_b = _parse_date(value_b)
        missing = date_a is None or date_b is None
        if missing:
            return {
                f"{column}_date_diff_days": None,
                f"{column}_either_missing": True,
            }
        diff = abs((date_a - date_b).days)
        return {
            f"{column}_date_diff_days": diff,
            f"{column}_either_missing": False,
        }


@register("date_within_tolerance")
class DateWithinToleranceComputer(FeatureComputer):
    """Boolean flag: dates are within a configurable tolerance window.

    The default tolerance of 3 days covers the most common re-entry error patterns:
    a record entered on the wrong day, an off-by-one from time-zone conversion, or a
    typo in the day field. The tolerance can be overridden at instantiation time.
    """

    def __init__(self, tolerance_days: int = _DEFAULT_TOLERANCE_DAYS) -> None:
        """Initialise with a configurable tolerance window.

        Args:
            tolerance_days: Maximum day difference to consider a match.
                Defaults to 3.
        """
        self.tolerance_days = tolerance_days

    def feature_names(self, column: str) -> list[str]:
        """Return feature names produced for *column*."""
        return [f"{column}_date_within_tolerance", f"{column}_either_missing"]

    def compute(
        self,
        value_a: str | None,
        value_b: str | None,
        column: str,
    ) -> dict[str, float | int | bool | None]:
        """Compute within-tolerance date match feature.

        Args:
            value_a: Date value from record A (any parseable format), or None.
            value_b: Date value from record B (any parseable format), or None.
            column: Column name used to prefix output feature keys.

        Returns:
            Dict with ``{column}_date_within_tolerance`` (bool or None) and
            ``{column}_either_missing`` (bool). None is returned when either
            value cannot be parsed.
        """
        date_a = _parse_date(value_a)
        date_b = _parse_date(value_b)
        missing = date_a is None or date_b is None
        if missing:
            return {
                f"{column}_date_within_tolerance": None,
                f"{column}_either_missing": True,
            }
        diff = abs((date_a - date_b).days)
        return {
            f"{column}_date_within_tolerance": diff <= self.tolerance_days,
            f"{column}_either_missing": False,
        }
