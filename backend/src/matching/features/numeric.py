"""Phone number and general numeric feature computers.

Phone numbers are treated separately from plain numerics because they are stored
as formatted strings ("555-1234", "(555) 123-4567") and the relevant comparison is
on the underlying digit sequence, not the numeric value. The digit-based features
detect exact matches after stripping formatting, partial overlap (useful when one
record has an extension appended), and transpositions (common data-entry error).

General numeric features (abs_diff, rel_diff) apply to columns like age, revenue,
or any field where the *magnitude* of the difference matters rather than string
similarity.
"""

from __future__ import annotations

import re
from collections import Counter

from src.matching.features.base import FeatureComputer, register


def _digits_only(value: str | None) -> str | None:
    """Strip all non-digit characters and return the digit string.

    Returns None if the result is empty or the input is missing.
    """
    if not value:
        return None
    digits = re.sub(r"\D", "", value)
    return digits if digits else None


def _parse_float(value: str | None) -> float | None:
    """Parse a string to float, returning None on failure."""
    if not value:
        return None
    try:
        return float(str(value).strip().replace(",", ""))
    except (ValueError, TypeError):
        return None


@register("phone_exact_digits")
class PhoneExactDigitsComputer(FeatureComputer):
    """Exact match on the digit-only representation of a phone number.

    Strips all formatting (spaces, dashes, parentheses, dots) before comparing,
    so "555-1234" and "(555) 1234" are treated as identical.
    """

    def feature_names(self, column: str) -> list[str]:
        """Return feature names produced for *column*."""
        return [f"{column}_phone_exact_digits", f"{column}_either_missing"]

    def compute(
        self,
        value_a: str | None,
        value_b: str | None,
        column: str,
    ) -> dict[str, float | int | bool | None]:
        """Compute phone exact-digits feature.

        Args:
            value_a: Phone value from record A, or None.
            value_b: Phone value from record B, or None.
            column: Column name used to prefix output feature keys.

        Returns:
            Dict with ``{column}_phone_exact_digits`` (bool or None) and
            ``{column}_either_missing`` (bool).
        """
        digits_a = _digits_only(value_a)
        digits_b = _digits_only(value_b)
        missing = digits_a is None or digits_b is None
        if missing:
            return {
                f"{column}_phone_exact_digits": None,
                f"{column}_either_missing": True,
            }
        return {
            f"{column}_phone_exact_digits": digits_a == digits_b,
            f"{column}_either_missing": False,
        }


@register("phone_digit_overlap")
class PhoneDigitOverlapComputer(FeatureComputer):
    """Jaccard similarity on the digit multisets of two phone numbers.

    Treats the digit string as a multiset (bag of digits) and computes the Jaccard
    coefficient: |intersection| / |union|. This is tolerant of transpositions and
    partial matches (e.g., one number includes a country code the other omits).
    """

    def feature_names(self, column: str) -> list[str]:
        """Return feature names produced for *column*."""
        return [f"{column}_phone_digit_overlap", f"{column}_either_missing"]

    def compute(
        self,
        value_a: str | None,
        value_b: str | None,
        column: str,
    ) -> dict[str, float | int | bool | None]:
        """Compute phone digit-overlap (Jaccard on multisets) feature.

        Args:
            value_a: Phone value from record A, or None.
            value_b: Phone value from record B, or None.
            column: Column name used to prefix output feature keys.

        Returns:
            Dict with ``{column}_phone_digit_overlap`` (float in [0, 1] or None) and
            ``{column}_either_missing`` (bool).
        """
        digits_a = _digits_only(value_a)
        digits_b = _digits_only(value_b)
        missing = digits_a is None or digits_b is None
        if missing:
            return {
                f"{column}_phone_digit_overlap": None,
                f"{column}_either_missing": True,
            }
        counter_a = Counter(digits_a)
        counter_b = Counter(digits_b)
        # Multiset intersection: sum of min counts; union: sum of max counts
        intersection = sum((counter_a & counter_b).values())
        union = sum((counter_a | counter_b).values())
        jaccard = intersection / union if union > 0 else 0.0
        return {
            f"{column}_phone_digit_overlap": jaccard,
            f"{column}_either_missing": False,
        }


@register("phone_transposed")
class PhoneTransposedComputer(FeatureComputer):
    """Detect whether two phone numbers contain the same digits in a different order.

    A positive result (same sorted digits, different string) is a strong signal of
    a data-entry transposition error — one of the most common mistakes when manually
    entering phone numbers.
    """

    def feature_names(self, column: str) -> list[str]:
        """Return feature names produced for *column*."""
        return [f"{column}_phone_transposed", f"{column}_either_missing"]

    def compute(
        self,
        value_a: str | None,
        value_b: str | None,
        column: str,
    ) -> dict[str, float | int | bool | None]:
        """Compute phone transposition feature.

        Args:
            value_a: Phone value from record A, or None.
            value_b: Phone value from record B, or None.
            column: Column name used to prefix output feature keys.

        Returns:
            Dict with ``{column}_phone_transposed`` (bool or None) and
            ``{column}_either_missing`` (bool). True means the digit sets match
            but the original strings differ — a likely transposition.
        """
        digits_a = _digits_only(value_a)
        digits_b = _digits_only(value_b)
        missing = digits_a is None or digits_b is None
        if missing:
            return {
                f"{column}_phone_transposed": None,
                f"{column}_either_missing": True,
            }
        # Same sorted digits but different digit sequences => transposition
        transposed = (sorted(digits_a) == sorted(digits_b)) and (digits_a != digits_b)
        return {
            f"{column}_phone_transposed": transposed,
            f"{column}_either_missing": False,
        }


@register("abs_diff")
class AbsDiffComputer(FeatureComputer):
    """Absolute numeric difference between two values.

    Useful for numeric identifiers, ages, and amounts where the raw distance
    between values is the relevant signal (as opposed to string similarity).
    Returns None if either value cannot be parsed as a float.
    """

    def feature_names(self, column: str) -> list[str]:
        """Return feature names produced for *column*."""
        return [f"{column}_abs_diff", f"{column}_either_missing"]

    def compute(
        self,
        value_a: str | None,
        value_b: str | None,
        column: str,
    ) -> dict[str, float | int | bool | None]:
        """Compute absolute numeric difference.

        Args:
            value_a: Numeric value from record A (as string), or None.
            value_b: Numeric value from record B (as string), or None.
            column: Column name used to prefix output feature keys.

        Returns:
            Dict with ``{column}_abs_diff`` (float or None) and
            ``{column}_either_missing`` (bool).
        """
        float_a = _parse_float(value_a)
        float_b = _parse_float(value_b)
        missing = float_a is None or float_b is None
        if missing:
            return {
                f"{column}_abs_diff": None,
                f"{column}_either_missing": True,
            }
        return {
            f"{column}_abs_diff": abs(float_a - float_b),
            f"{column}_either_missing": False,
        }


@register("rel_diff")
class RelDiffComputer(FeatureComputer):
    """Relative numeric difference: |a - b| / max(|a|, |b|).

    Normalises the absolute difference by the larger magnitude, giving a
    scale-invariant measure. Useful when comparing values that can vary widely
    in scale (e.g., revenue figures ranging from thousands to millions).
    Returns None if either value cannot be parsed or if both values are zero.
    """

    def feature_names(self, column: str) -> list[str]:
        """Return feature names produced for *column*."""
        return [f"{column}_rel_diff", f"{column}_either_missing"]

    def compute(
        self,
        value_a: str | None,
        value_b: str | None,
        column: str,
    ) -> dict[str, float | int | bool | None]:
        """Compute relative numeric difference.

        Args:
            value_a: Numeric value from record A (as string), or None.
            value_b: Numeric value from record B (as string), or None.
            column: Column name used to prefix output feature keys.

        Returns:
            Dict with ``{column}_rel_diff`` (float or None) and
            ``{column}_either_missing`` (bool). None is returned when both
            values are zero (division undefined) or when parsing fails.
        """
        float_a = _parse_float(value_a)
        float_b = _parse_float(value_b)
        missing = float_a is None or float_b is None
        if missing:
            return {
                f"{column}_rel_diff": None,
                f"{column}_either_missing": True,
            }
        denominator = max(abs(float_a), abs(float_b))
        if denominator == 0.0:
            # Both values are zero — identical, but relative diff is undefined
            return {
                f"{column}_rel_diff": None,
                f"{column}_either_missing": False,
            }
        return {
            f"{column}_rel_diff": abs(float_a - float_b) / denominator,
            f"{column}_either_missing": False,
        }
