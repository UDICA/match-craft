"""Address feature computers for record comparison.

Provides normalized address comparison features. String-based features
(Jaro-Winkler, token overlap) are applied to address columns via the standard
string and exact feature computers — this module handles the address-specific
normalization step.
"""

import re

from src.matching.features.base import FeatureComputer, register

# ---------------------------------------------------------------------------
# Abbreviation mapping — keys are full words, values are canonical short forms.
# Replacements are applied as whole-word substitutions (word boundaries) to
# avoid mangling words like "boulevard" in "boulevardier" (unlikely in an
# address, but defensive is better).
# ---------------------------------------------------------------------------
_ABBREV: dict[str, str] = {
    "street": "st",
    "avenue": "ave",
    "boulevard": "blvd",
    "drive": "dr",
    "lane": "ln",
    "road": "rd",
    "court": "ct",
    "place": "pl",
    "circle": "cir",
    "apartment": "apt",
    "suite": "ste",
    "building": "bldg",
    "number": "#",
}

# Pre-compile one pattern per abbreviation for efficiency across many pairs.
_ABBREV_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b" + full + r"\b"), short)
    for full, short in _ABBREV.items()
]


def normalize_address(value: str) -> str:
    """Return a canonical form of an address string.

    Transformations applied (in order):
    1. Lowercase
    2. Replace common address abbreviations with their short forms
       (whole-word matches only, e.g. "street" -> "st")
    3. Collapse and strip extra whitespace

    Args:
        value: Raw address string.

    Returns:
        Normalized address string.
    """
    lowered = value.lower()
    for pattern, replacement in _ABBREV_PATTERNS:
        lowered = pattern.sub(replacement, lowered)
    return " ".join(lowered.split())


# ---------------------------------------------------------------------------
# Feature computers
# ---------------------------------------------------------------------------

@register("address_normalized_exact")
class AddressNormalizedExact(FeatureComputer):
    """Exact equality after address normalization.

    Catching pairs like "123 Main Street" / "123 Main St" that are identical
    once abbreviations are resolved. This is a cheap, high-precision signal —
    if the normalized forms are identical, the probability of a true match is
    very high regardless of what other features say.
    """

    def feature_names(self, column: str) -> list[str]:
        """Return names of features produced for *column*.

        Args:
            column: Column name (e.g. ``"street_address"``).

        Returns:
            List of two feature name strings.
        """
        return [
            f"{column}_address_normalized_exact",
            f"{column}_either_missing",
        ]

    def compute(
        self,
        value_a: str | None,
        value_b: str | None,
        column: str,
    ) -> dict[str, float | int | bool | None]:
        """Compute normalized-exact and missing-indicator features.

        When either value is absent the exact feature is set to ``None``
        (unknown, not False) and ``either_missing`` is ``True`` so downstream
        models can distinguish "definitely different" from "cannot compare".

        Args:
            value_a: Address string from record A, or ``None``/empty.
            value_b: Address string from record B, or ``None``/empty.
            column: Column name used to prefix feature keys.

        Returns:
            Dict with keys ``{column}_address_normalized_exact`` and
            ``{column}_either_missing``.
        """
        missing = self._either_missing(value_a, value_b)
        if missing:
            return {
                f"{column}_address_normalized_exact": None,
                f"{column}_either_missing": True,
            }

        norm_a = normalize_address(value_a)  # type: ignore[arg-type]
        norm_b = normalize_address(value_b)  # type: ignore[arg-type]

        return {
            f"{column}_address_normalized_exact": norm_a == norm_b,
            f"{column}_either_missing": False,
        }
