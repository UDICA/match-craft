import jellyfish

from src.matching.features.base import FeatureComputer, register


@register("soundex")
class SoundexComputer(FeatureComputer):
    """Phonetic feature computer using the Soundex algorithm.

    Soundex reduces a name to a letter followed by three digits that encode
    consonant sounds, making it effective at matching names that sound alike
    but are spelled differently (e.g. "Smith" / "Smyth", "Catherine" /
    "Katherine").

    Produces:
        {column}_soundex_match  (bool | None): True when both Soundex codes
            are equal; None when either value is missing.
        {column}_either_missing (bool): True when one or both values are
            null or empty.
    """

    def feature_names(self, column: str) -> list[str]:
        """Return feature names produced for ``column``."""
        return [f"{column}_soundex_match", f"{column}_either_missing"]

    def compute(
        self,
        value_a: str | None,
        value_b: str | None,
        column: str,
    ) -> dict[str, float | int | bool | None]:
        """Compute Soundex-based features for a pair of values.

        Args:
            value_a: Value from the first record; may be None or empty.
            value_b: Value from the second record; may be None or empty.
            column:  Column name used to prefix returned feature keys.

        Returns:
            Dict with ``{column}_soundex_match`` and
            ``{column}_either_missing``.
        """
        missing = self._either_missing(value_a, value_b)
        if missing:
            return {
                f"{column}_soundex_match": None,
                f"{column}_either_missing": True,
            }

        # jellyfish.soundex expects a non-empty string; strip whitespace so
        # that "  Smith  " and "Smith" are treated identically.
        code_a = jellyfish.soundex(value_a.strip())  # type: ignore[arg-type]
        code_b = jellyfish.soundex(value_b.strip())  # type: ignore[arg-type]

        return {
            f"{column}_soundex_match": code_a == code_b,
            f"{column}_either_missing": False,
        }


@register("metaphone")
class MetaphoneComputer(FeatureComputer):
    """Phonetic feature computer using the Metaphone algorithm.

    Metaphone is generally more accurate than Soundex because it uses a
    richer set of English pronunciation rules.  It handles common variant
    spellings well (e.g. "John" / "Jon", "Fischer" / "Fisher").

    Produces:
        {column}_metaphone_match  (bool | None): True when both Metaphone
            codes are equal; None when either value is missing.
        {column}_either_missing   (bool): True when one or both values are
            null or empty.
    """

    def feature_names(self, column: str) -> list[str]:
        """Return feature names produced for ``column``."""
        return [f"{column}_metaphone_match", f"{column}_either_missing"]

    def compute(
        self,
        value_a: str | None,
        value_b: str | None,
        column: str,
    ) -> dict[str, float | int | bool | None]:
        """Compute Metaphone-based features for a pair of values.

        Args:
            value_a: Value from the first record; may be None or empty.
            value_b: Value from the second record; may be None or empty.
            column:  Column name used to prefix returned feature keys.

        Returns:
            Dict with ``{column}_metaphone_match`` and
            ``{column}_either_missing``.
        """
        missing = self._either_missing(value_a, value_b)
        if missing:
            return {
                f"{column}_metaphone_match": None,
                f"{column}_either_missing": True,
            }

        code_a = jellyfish.metaphone(value_a.strip())  # type: ignore[arg-type]
        code_b = jellyfish.metaphone(value_b.strip())  # type: ignore[arg-type]

        return {
            f"{column}_metaphone_match": code_a == code_b,
            f"{column}_either_missing": False,
        }
