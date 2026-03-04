import logging

import pandas as pd

from src.matching.features.base import get_computer
from src.matching.features.cross_field import compute_cross_field_features

logger = logging.getLogger(__name__)


class ComparisonEngine:
    """Orchestrates feature computation for candidate pairs.

    Configured with a list of column comparison configs, each specifying
    which column to compare and which methods to apply.
    """

    def __init__(self, column_configs: list[dict]):
        """Initialize with column configs.

        Each config: {
            "column": str,
            "methods": [str, ...],
            "secondary_column": str | None  (for crossmatch)
        }
        """
        self.column_configs = column_configs
        self._computers: dict[str, list] = {}

        for cfg in column_configs:
            col = cfg["column"]
            methods = cfg.get("methods", [])
            self._computers[col] = []
            for method in methods:
                try:
                    computer = get_computer(method)
                    self._computers[col].append(computer)
                except ValueError:
                    logger.warning(
                        "Unknown method '%s' for column '%s', skipping",
                        method, col,
                    )

    def feature_names(self) -> list[str]:
        """Return all feature names this engine will produce."""
        names = []
        for cfg in self.column_configs:
            col = cfg["column"]
            for computer in self._computers.get(col, []):
                names.extend(computer.feature_names(col))

        # Cross-field features
        names.extend([
            "num_fields_exact_match",
            "num_fields_missing",
            "any_field_exact",
            "all_fields_above_threshold",
        ])
        return names

    def compare_pair(
        self,
        record_a: pd.Series,
        record_b: pd.Series,
    ) -> dict[str, float | int | bool | None]:
        """Compute all features for a single pair of records."""
        features: dict[str, float | int | bool | None] = {}
        columns_compared = []

        for cfg in self.column_configs:
            col_a = cfg["column"]
            col_b = cfg.get("secondary_column") or col_a
            columns_compared.append(col_a)

            val_a = record_a.get(col_a)
            val_b = record_b.get(col_b)

            # Normalize to str | None
            val_a = str(val_a) if val_a is not None else None
            val_b = str(val_b) if val_b is not None else None

            for computer in self._computers.get(col_a, []):
                result = computer.compute(val_a, val_b, col_a)
                features.update(result)

        # Add cross-field features
        cross = compute_cross_field_features(
            features, columns_compared,
        )
        features.update(cross)

        return features

    def compare_all_pairs(
        self,
        df: pd.DataFrame,
        pairs: list[tuple[int, int]],
        df2: pd.DataFrame | None = None,
        progress_callback=None,
    ) -> pd.DataFrame:
        """Compute features for all candidate pairs.

        Returns a DataFrame where each row is a pair and columns
        are feature values.
        """
        all_features = []
        total = len(pairs)

        for i, (idx_a, idx_b) in enumerate(pairs):
            record_a = df.iloc[idx_a]
            if df2 is not None:
                record_b = df2.iloc[idx_b]
            else:
                record_b = df.iloc[idx_b]

            feats = self.compare_pair(record_a, record_b)
            all_features.append(feats)

            if progress_callback and (i + 1) % 1000 == 0:
                progress_callback(i + 1, total)

        if not all_features:
            return pd.DataFrame(columns=self.feature_names())

        return pd.DataFrame(all_features)
