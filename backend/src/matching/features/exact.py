"""Email-specific feature computers.

Email comparison is handled as a special case because an email address has two
semantically distinct parts — the local part (before @) and the domain (after @) —
that carry very different match signals. An exact match of the full address is a
strong deduplication signal, but agreeing on just the domain (both @gmail.com) is
nearly meaningless, while agreeing on the local part (jsmith) at different domains
can suggest the same person across work/personal accounts.
"""

from __future__ import annotations

import jellyfish

from src.matching.features.base import FeatureComputer, register


def _split_email(value: str | None) -> tuple[str, str] | None:
    """Split an email address into (local, domain) parts.

    Returns None if the value is missing or does not contain exactly one '@'.
    """
    if not value:
        return None
    parts = value.strip().split("@")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        return None
    return parts[0].lower(), parts[1].lower()


@register("email_exact")
class EmailExactComputer(FeatureComputer):
    """Exact match on the full email address (case-insensitive)."""

    def feature_names(self, column: str) -> list[str]:
        """Return feature names produced for *column*."""
        return [f"{column}_email_exact", f"{column}_either_missing"]

    def compute(
        self,
        value_a: str | None,
        value_b: str | None,
        column: str,
    ) -> dict[str, float | int | bool | None]:
        """Compute email exact-match feature.

        Args:
            value_a: Email address from record A, or None.
            value_b: Email address from record B, or None.
            column: Column name used to prefix output feature keys.

        Returns:
            Dict with ``{column}_email_exact`` (bool or None) and
            ``{column}_either_missing`` (bool).
        """
        missing = self._either_missing(value_a, value_b)
        if missing:
            return {
                f"{column}_email_exact": None,
                f"{column}_either_missing": True,
            }
        exact = value_a.strip().lower() == value_b.strip().lower()
        return {
            f"{column}_email_exact": exact,
            f"{column}_either_missing": False,
        }


@register("email_domain")
class EmailDomainComputer(FeatureComputer):
    """Match on the domain portion of each email address (after @).

    Agreeing on domain alone is a weak signal for common providers like gmail.com,
    but can be informative for corporate domains where every employee shares the same
    @company.com address.
    """

    def feature_names(self, column: str) -> list[str]:
        """Return feature names produced for *column*."""
        return [f"{column}_email_domain_match", f"{column}_either_missing"]

    def compute(
        self,
        value_a: str | None,
        value_b: str | None,
        column: str,
    ) -> dict[str, float | int | bool | None]:
        """Compute email domain-match feature.

        Args:
            value_a: Email address from record A, or None.
            value_b: Email address from record B, or None.
            column: Column name used to prefix output feature keys.

        Returns:
            Dict with ``{column}_email_domain_match`` (bool or None) and
            ``{column}_either_missing`` (bool).
        """
        parts_a = _split_email(value_a)
        parts_b = _split_email(value_b)
        missing = parts_a is None or parts_b is None
        if missing:
            return {
                f"{column}_email_domain_match": None,
                f"{column}_either_missing": True,
            }
        domain_match = parts_a[1] == parts_b[1]
        return {
            f"{column}_email_domain_match": domain_match,
            f"{column}_either_missing": False,
        }


@register("email_local_jw")
class EmailLocalJWComputer(FeatureComputer):
    """Jaro-Winkler similarity on the local part of each email address (before @).

    The local part often encodes a person's name (jsmith, john.smith, j.smith).
    Jaro-Winkler rewards shared prefixes, making it well-suited for name-like
    strings where the first few characters are the most stable.
    """

    def feature_names(self, column: str) -> list[str]:
        """Return feature names produced for *column*."""
        return [f"{column}_email_local_jw", f"{column}_either_missing"]

    def compute(
        self,
        value_a: str | None,
        value_b: str | None,
        column: str,
    ) -> dict[str, float | int | bool | None]:
        """Compute Jaro-Winkler similarity on the email local part.

        Args:
            value_a: Email address from record A, or None.
            value_b: Email address from record B, or None.
            column: Column name used to prefix output feature keys.

        Returns:
            Dict with ``{column}_email_local_jw`` (float in [0, 1] or None) and
            ``{column}_either_missing`` (bool).
        """
        parts_a = _split_email(value_a)
        parts_b = _split_email(value_b)
        missing = parts_a is None or parts_b is None
        if missing:
            return {
                f"{column}_email_local_jw": None,
                f"{column}_either_missing": True,
            }
        score = jellyfish.jaro_winkler_similarity(parts_a[0], parts_b[0])
        return {
            f"{column}_email_local_jw": score,
            f"{column}_either_missing": False,
        }
