"""String similarity feature computers.

Each class implements FeatureComputer and is registered under a method name.
Supported methods: jaro_winkler, levenshtein, exact, contains, startswith,
length_diff, cosine_ngram, token_overlap.

When either input value is None or empty, the similarity feature is set to
None and the ``{column}_either_missing`` flag is set to True. This lets the
downstream supervised model learn how to treat missingness explicitly rather
than having it silently produce a zero score.
"""

from __future__ import annotations

import math
from collections import Counter

import jellyfish

from src.matching.features.base import FeatureComputer, register

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _norm(value: str | None) -> str | None:
    """Strip whitespace and lower-case a value; return None if empty."""
    if value is None:
        return None
    stripped = value.strip().lower()
    return stripped if stripped else None


# ---------------------------------------------------------------------------
# Registered feature computers
# ---------------------------------------------------------------------------

@register("jaro_winkler")
class JaroWinklerComputer(FeatureComputer):
    """Jaro-Winkler similarity between two strings.

    Well-suited for short strings such as personal names because it gives
    extra weight to a common prefix — which matters when names like
    "Jonathan" and "Jon" share a leading substring.
    """

    def feature_names(self, column: str) -> list[str]:
        """Return feature names for this computer."""
        return [f"{column}_jaro_winkler", f"{column}_either_missing"]

    def compute(
        self,
        value_a: str | None,
        value_b: str | None,
        column: str,
    ) -> dict[str, float | int | bool | None]:
        """Compute Jaro-Winkler similarity.

        Args:
            value_a: Value from the first record.
            value_b: Value from the second record.
            column: Column name used to prefix feature keys.

        Returns:
            Dict with ``{column}_jaro_winkler`` (float 0-1 or None) and
            ``{column}_either_missing`` (bool).
        """
        a, b = _norm(value_a), _norm(value_b)
        missing = self._either_missing(a, b)
        score: float | None = None if missing else jellyfish.jaro_winkler_similarity(a, b)
        return {
            f"{column}_jaro_winkler": score,
            f"{column}_either_missing": missing,
        }


@register("levenshtein")
class LevenshteinComputer(FeatureComputer):
    """Normalized Levenshtein (edit) distance as a similarity score.

    Raw edit distance is divided by the length of the longer string so the
    result is always in [0, 1], making it comparable across fields of
    different average lengths.  A score of 1 means identical; 0 means
    completely dissimilar.
    """

    def feature_names(self, column: str) -> list[str]:
        """Return feature names for this computer."""
        return [f"{column}_levenshtein_norm", f"{column}_either_missing"]

    def compute(
        self,
        value_a: str | None,
        value_b: str | None,
        column: str,
    ) -> dict[str, float | int | bool | None]:
        """Compute normalized Levenshtein similarity.

        Args:
            value_a: Value from the first record.
            value_b: Value from the second record.
            column: Column name used to prefix feature keys.

        Returns:
            Dict with ``{column}_levenshtein_norm`` (float 0-1 or None) and
            ``{column}_either_missing`` (bool).
        """
        a, b = _norm(value_a), _norm(value_b)
        missing = self._either_missing(a, b)
        score: float | None = None
        if not missing:
            dist = jellyfish.levenshtein_distance(a, b)
            max_len = max(len(a), len(b))
            # max_len > 0 is guaranteed because _norm returns None for empty
            score = 1.0 - dist / max_len
        return {
            f"{column}_levenshtein_norm": score,
            f"{column}_either_missing": missing,
        }


@register("exact")
class ExactComputer(FeatureComputer):
    """Case-insensitive exact match after stripping whitespace.

    Useful as a binary anchor: even when fuzzy scores vary, an exact match
    is an unambiguous signal.
    """

    def feature_names(self, column: str) -> list[str]:
        """Return feature names for this computer."""
        return [f"{column}_exact", f"{column}_either_missing"]

    def compute(
        self,
        value_a: str | None,
        value_b: str | None,
        column: str,
    ) -> dict[str, float | int | bool | None]:
        """Compute case-insensitive exact match.

        Args:
            value_a: Value from the first record.
            value_b: Value from the second record.
            column: Column name used to prefix feature keys.

        Returns:
            Dict with ``{column}_exact`` (bool or None) and
            ``{column}_either_missing`` (bool).
        """
        a, b = _norm(value_a), _norm(value_b)
        missing = self._either_missing(a, b)
        match: bool | None = None if missing else (a == b)
        return {
            f"{column}_exact": match,
            f"{column}_either_missing": missing,
        }


@register("contains")
class ContainsComputer(FeatureComputer):
    """True when one value is a substring of the other (case-insensitive).

    Catches abbreviation-style duplicates such as "Robert" / "Rob" or
    "International Business Machines" / "IBM" (when one record uses an
    informal shortening the other does not).
    """

    def feature_names(self, column: str) -> list[str]:
        """Return feature names for this computer."""
        return [f"{column}_contains", f"{column}_either_missing"]

    def compute(
        self,
        value_a: str | None,
        value_b: str | None,
        column: str,
    ) -> dict[str, float | int | bool | None]:
        """Compute bidirectional substring containment.

        Args:
            value_a: Value from the first record.
            value_b: Value from the second record.
            column: Column name used to prefix feature keys.

        Returns:
            Dict with ``{column}_contains`` (bool or None) and
            ``{column}_either_missing`` (bool).
        """
        a, b = _norm(value_a), _norm(value_b)
        missing = self._either_missing(a, b)
        match: bool | None = None if missing else (a in b or b in a)
        return {
            f"{column}_contains": match,
            f"{column}_either_missing": missing,
        }


@register("startswith")
class StartsWithComputer(FeatureComputer):
    """True when one value starts with the other (case-insensitive).

    Specifically useful for abbreviated first names: "J." matching "John",
    or "St." matching "Street" in address fields.
    """

    def feature_names(self, column: str) -> list[str]:
        """Return feature names for this computer."""
        return [f"{column}_startswith", f"{column}_either_missing"]

    def compute(
        self,
        value_a: str | None,
        value_b: str | None,
        column: str,
    ) -> dict[str, float | int | bool | None]:
        """Compute bidirectional startswith check.

        Args:
            value_a: Value from the first record.
            value_b: Value from the second record.
            column: Column name used to prefix feature keys.

        Returns:
            Dict with ``{column}_startswith`` (bool or None) and
            ``{column}_either_missing`` (bool).
        """
        a, b = _norm(value_a), _norm(value_b)
        missing = self._either_missing(a, b)
        if missing:
            match: bool | None = None
        else:
            # Strip trailing dots to handle initials like "J." → "j"
            a_clean = a.rstrip(".")
            b_clean = b.rstrip(".")
            match = (
                a_clean.startswith(b_clean)
                or b_clean.startswith(a_clean)
            )
        return {
            f"{column}_startswith": match,
            f"{column}_either_missing": missing,
        }


@register("length_diff")
class LengthDiffComputer(FeatureComputer):
    """Absolute difference in character count between the two values.

    A large length difference is a weak signal against a match (a first name
    of 3 characters is unlikely to be the same person as one with 14
    characters), while a difference of zero is a weak positive signal.
    """

    def feature_names(self, column: str) -> list[str]:
        """Return feature names for this computer."""
        return [f"{column}_length_diff", f"{column}_either_missing"]

    def compute(
        self,
        value_a: str | None,
        value_b: str | None,
        column: str,
    ) -> dict[str, float | int | bool | None]:
        """Compute absolute length difference.

        Args:
            value_a: Value from the first record.
            value_b: Value from the second record.
            column: Column name used to prefix feature keys.

        Returns:
            Dict with ``{column}_length_diff`` (int or None) and
            ``{column}_either_missing`` (bool).
        """
        a, b = _norm(value_a), _norm(value_b)
        missing = self._either_missing(a, b)
        diff: int | None = None if missing else abs(len(a) - len(b))
        return {
            f"{column}_length_diff": diff,
            f"{column}_either_missing": missing,
        }


@register("cosine_ngram")
class CosineNgramComputer(FeatureComputer):
    """Cosine similarity on character 3-gram frequency vectors.

    Unlike token-level methods, character n-grams capture sub-word patterns,
    making them robust to typographical errors inside words.  Particularly
    useful for longer strings such as company names or street addresses where
    a single transposition or insertion should not dominate the score.
    """

    _N = 3  # trigrams

    def feature_names(self, column: str) -> list[str]:
        """Return feature names for this computer."""
        return [f"{column}_cosine_ngram", f"{column}_either_missing"]

    @staticmethod
    def _ngrams(text: str, n: int) -> Counter:
        """Return a Counter of character n-grams for *text*."""
        return Counter(text[i: i + n] for i in range(len(text) - n + 1))

    @staticmethod
    def _cosine(c1: Counter, c2: Counter) -> float:
        """Compute cosine similarity between two Counter objects."""
        # Dot product of the two vectors
        dot = sum(c1[k] * c2[k] for k in c1 if k in c2)
        mag1 = math.sqrt(sum(v * v for v in c1.values()))
        mag2 = math.sqrt(sum(v * v for v in c2.values()))
        if mag1 == 0.0 or mag2 == 0.0:
            return 0.0
        return dot / (mag1 * mag2)

    def compute(
        self,
        value_a: str | None,
        value_b: str | None,
        column: str,
    ) -> dict[str, float | int | bool | None]:
        """Compute cosine similarity on character 3-gram vectors.

        Strings shorter than 3 characters produce no trigrams; in that case
        the score falls back to exact equality (1.0 or 0.0) to avoid a
        spurious zero on very short values.

        Args:
            value_a: Value from the first record.
            value_b: Value from the second record.
            column: Column name used to prefix feature keys.

        Returns:
            Dict with ``{column}_cosine_ngram`` (float 0-1 or None) and
            ``{column}_either_missing`` (bool).
        """
        a, b = _norm(value_a), _norm(value_b)
        missing = self._either_missing(a, b)
        score: float | None = None
        if not missing:
            ca = self._ngrams(a, self._N)
            cb = self._ngrams(b, self._N)
            if not ca or not cb:
                # Strings too short to produce trigrams — fall back to exact
                score = 1.0 if a == b else 0.0
            else:
                score = self._cosine(ca, cb)
        return {
            f"{column}_cosine_ngram": score,
            f"{column}_either_missing": missing,
        }


@register("token_overlap")
class TokenOverlapComputer(FeatureComputer):
    """Jaccard similarity of whitespace-delimited word tokens (case-insensitive).

    Captures set-level similarity independent of word order.  Useful for
    multi-word fields such as full addresses ("123 Main St Apt 4" vs
    "Apt 4, 123 Main Street") where reordering should not reduce the score.
    """

    def feature_names(self, column: str) -> list[str]:
        """Return feature names for this computer."""
        return [f"{column}_token_overlap", f"{column}_either_missing"]

    def compute(
        self,
        value_a: str | None,
        value_b: str | None,
        column: str,
    ) -> dict[str, float | int | bool | None]:
        """Compute Jaccard similarity on word token sets.

        Args:
            value_a: Value from the first record.
            value_b: Value from the second record.
            column: Column name used to prefix feature keys.

        Returns:
            Dict with ``{column}_token_overlap`` (float 0-1 or None) and
            ``{column}_either_missing`` (bool).
        """
        a, b = _norm(value_a), _norm(value_b)
        missing = self._either_missing(a, b)
        score: float | None = None
        if not missing:
            set_a = set(a.split())
            set_b = set(b.split())
            union = set_a | set_b
            # Union is non-empty because both strings are non-empty after _norm
            score = len(set_a & set_b) / len(union)
        return {
            f"{column}_token_overlap": score,
            f"{column}_either_missing": missing,
        }
