"""LightGBM-based supervised match classifier.

Trains on labeled record pairs (represented as comparison feature vectors)
and predicts match probability for all candidate pairs.  LightGBM is chosen
because it handles mixed feature types (continuous similarity scores + boolean
flags) natively, captures field interactions that Fellegi-Sunter's independence
assumption misses, and trains quickly on the small labeled sets typical in
record linkage workflows.
"""

from __future__ import annotations

import logging
import pickle
from pathlib import Path
from typing import Any

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_score

logger = logging.getLogger(__name__)

# Minimum number of labeled examples required before training is attempted.
MIN_TRAINING_SAMPLES = 10

# Minimum samples in the minority class required to enable Optuna tuning.
# Below this threshold, cross-validation variance is too high to trust.
MIN_OPTUNA_SAMPLES = 50


class MatchClassifier:
    """Binary classifier that distinguishes matching from non-matching record pairs.

    Workflow:
        1. ``train()`` — fit LightGBM on labeled pairs; optionally tune via Optuna.
        2. ``predict_proba()`` — score all candidate pairs.
        3. ``classify()`` — bucket probabilities into match / possible / non_match.
        4. ``serialize()`` / ``deserialize()`` — persist and reload for later runs.
    """

    def __init__(self) -> None:
        self.model: lgb.LGBMClassifier | None = None
        self.feature_names: list[str] = []

    # ------------------------------------------------------------------
    # Training
    # ------------------------------------------------------------------

    def train(
        self,
        features: pd.DataFrame,
        y: np.ndarray,
        use_optuna: bool = False,
        n_trials: int = 20,
    ) -> dict[str, float]:
        """Train the classifier on labeled comparison feature vectors.

        Args:
            features: Feature matrix; one row per labeled pair, one column per
               comparison feature (e.g. ``first_name_jaro_winkler``,
               ``email_exact``, ``phone_digit_overlap`` …).
            y: Binary labels — 1 for confirmed match, 0 for non-match.
               Must be aligned row-for-row with *features*.
            use_optuna: When *True* and ``len(y) >= MIN_OPTUNA_SAMPLES``,
               run Optuna hyperparameter search before final training.
            n_trials: Number of Optuna trials to run (ignored when Optuna
               is skipped).

        Returns:
            Dictionary of evaluation metrics computed via cross-validation
            (or a single held-out fold when the dataset is very small):
            ``accuracy``, ``precision``, ``recall``, ``f1``, ``brier``.

        Raises:
            ValueError: If *features* and *y* have different lengths, or if
               the dataset is too small to train (< ``MIN_TRAINING_SAMPLES``).
        """
        if len(features) != len(y):
            raise ValueError(
                f"features has {len(features)} rows but y has {len(y)} elements "
                f"— they must match."
            )
        if len(y) < MIN_TRAINING_SAMPLES:
            raise ValueError(
                f"Need at least {MIN_TRAINING_SAMPLES} labeled pairs to train; "
                f"got {len(y)}.  Label more pairs before training."
            )

        self.feature_names = list(features.columns)
        x_arr = features.to_numpy()

        params = self._default_params()

        if use_optuna and len(y) >= MIN_OPTUNA_SAMPLES:
            logger.info(
                "Running Optuna hyperparameter search (%d trials, %d samples).",
                n_trials,
                len(y),
            )
            params = self._optuna_tune(x_arr, y, n_trials=n_trials)
        else:
            if use_optuna:
                logger.info(
                    "Optuna requested but only %d samples available "
                    "(need %d).  Using default params.",
                    len(y),
                    MIN_OPTUNA_SAMPLES,
                )

        self.model = lgb.LGBMClassifier(**params)
        self.model.fit(x_arr, y)

        metrics = self._evaluate(x_arr, y)
        logger.info(
            "Training complete — accuracy=%.3f  f1=%.3f  brier=%.4f",
            metrics["accuracy"],
            metrics["f1"],
            metrics["brier"],
        )
        return metrics

    # ------------------------------------------------------------------
    # Inference
    # ------------------------------------------------------------------

    def predict_proba(self, features: pd.DataFrame) -> np.ndarray:
        """Return match probability for each candidate pair.

        Args:
            features: Feature matrix with the same columns used during training.

        Returns:
            1-D array of floats in [0, 1], one per row in *features*.

        Raises:
            RuntimeError: If called before ``train()``.
        """
        if self.model is None:
            raise RuntimeError(
                "Model has not been trained yet.  Call train() first."
            )
        proba_2d: np.ndarray = self.model.predict_proba(features.to_numpy())
        return proba_2d[:, 1]  # probability of the positive (match) class

    def classify(
        self,
        probabilities: np.ndarray,
        upper_threshold: float = 0.85,
        lower_threshold: float = 0.30,
    ) -> list[str]:
        """Bucket match probabilities into human-readable categories.

        Args:
            probabilities: 1-D array of match probabilities from
               ``predict_proba()``.
            upper_threshold: Pairs with P(match) >= this value are classified
               as ``"match"``.  Defaults to 0.85.
            lower_threshold: Pairs with P(match) <= this value are classified
               as ``"non_match"``.  Defaults to 0.30.

        Returns:
            List of strings — one of ``"match"``, ``"non_match"``, or
            ``"possible"`` for each input probability.

        Raises:
            ValueError: If *lower_threshold* >= *upper_threshold*.
        """
        if lower_threshold >= upper_threshold:
            raise ValueError(
                f"lower_threshold ({lower_threshold}) must be less than "
                f"upper_threshold ({upper_threshold})."
            )

        labels: list[str] = []
        for p in probabilities:
            if p >= upper_threshold:
                labels.append("match")
            elif p <= lower_threshold:
                labels.append("non_match")
            else:
                labels.append("possible")
        return labels

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def serialize(self, path: Path) -> None:
        """Persist the trained classifier to disk.

        The entire ``MatchClassifier`` instance (model weights + feature
        names) is written as a pickle file so it can be reloaded and applied
        to a future batch from the same data source without retraining.

        Args:
            path: Destination file path (e.g. ``models/lgbm_v1.pkl``).
               Parent directories are created if they do not exist.

        Raises:
            RuntimeError: If called before the model has been trained.
        """
        if self.model is None:
            raise RuntimeError(
                "Cannot serialize an untrained model.  Call train() first."
            )
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("wb") as fh:
            pickle.dump(self, fh, protocol=pickle.HIGHEST_PROTOCOL)
        logger.info("Model serialized to %s", path)

    @classmethod
    def deserialize(cls, path: Path) -> MatchClassifier:
        """Load a previously serialized ``MatchClassifier`` from disk.

        Args:
            path: Path to the ``.pkl`` file written by ``serialize()``.

        Returns:
            A fully initialized ``MatchClassifier`` ready for inference.

        Raises:
            FileNotFoundError: If *path* does not exist.
            TypeError: If the file does not contain a ``MatchClassifier``.
        """
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Model file not found: {path}")
        with path.open("rb") as fh:
            obj = pickle.load(fh)
        if not isinstance(obj, cls):
            raise TypeError(
                f"Expected a {cls.__name__} at {path}, got {type(obj).__name__}."
            )
        logger.info("Model loaded from %s  (features: %d)", path, len(obj.feature_names))
        return obj

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _default_params() -> dict[str, Any]:
        """Return sensible LightGBM defaults for small record-linkage datasets.

        ``class_weight="balanced"`` compensates for the label imbalance that
        almost always exists (non-matches vastly outnumber matches in any
        realistic dataset).
        """
        return {
            "n_estimators": 100,
            "max_depth": 5,
            "learning_rate": 0.1,
            "num_leaves": 31,
            "min_child_samples": 5,
            "class_weight": "balanced",
            "random_state": 42,
            "verbose": -1,
        }

    @staticmethod
    def _optuna_tune(
        x_arr: np.ndarray,
        y: np.ndarray,
        n_trials: int = 20,
    ) -> dict[str, Any]:
        """Search for better LightGBM hyperparameters using Optuna.

        Uses 3-fold stratified cross-validation scored by macro F1.  The best
        parameter set found is returned and used for the final training run.

        Args:
            x_arr: Numpy feature matrix.
            y: Binary label array.
            n_trials: Number of Optuna trials.

        Returns:
            Dictionary of LightGBM constructor kwargs for the winning trial.
        """
        import optuna

        optuna.logging.set_verbosity(optuna.logging.WARNING)

        cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=42)

        def objective(trial: optuna.Trial) -> float:
            params: dict[str, Any] = {
                "n_estimators": trial.suggest_int("n_estimators", 50, 300),
                "max_depth": trial.suggest_int("max_depth", 3, 8),
                "learning_rate": trial.suggest_float(
                    "learning_rate", 0.01, 0.3, log=True
                ),
                "num_leaves": trial.suggest_int("num_leaves", 15, 63),
                "min_child_samples": trial.suggest_int("min_child_samples", 3, 20),
                "class_weight": "balanced",
                "random_state": 42,
                "verbose": -1,
            }
            clf = lgb.LGBMClassifier(**params)
            scores = cross_val_score(
                clf, x_arr, y, cv=cv, scoring="f1_macro", n_jobs=-1
            )
            return float(scores.mean())

        study = optuna.create_study(direction="maximize")
        study.optimize(objective, n_trials=n_trials, show_progress_bar=False)

        best = study.best_params
        logger.info(
            "Optuna finished — best F1=%.4f  params=%s",
            study.best_value,
            best,
        )
        return {
            "n_estimators": best["n_estimators"],
            "max_depth": best["max_depth"],
            "learning_rate": best["learning_rate"],
            "num_leaves": best["num_leaves"],
            "min_child_samples": best["min_child_samples"],
            "class_weight": "balanced",
            "random_state": 42,
            "verbose": -1,
        }

    def _evaluate(self, x_arr: np.ndarray, y: np.ndarray) -> dict[str, float]:
        """Compute metrics using cross-validation when possible, else resubstitution.

        For very small datasets (< 2 × n_splits samples in the minority class)
        cross-validation folds may be degenerate, so we fall back to
        resubstitution scores as a rough indicator — the caller should treat
        those numbers with appropriate skepticism.
        """
        n_pos = int(y.sum())
        n_splits = 3

        try:
            if n_pos < n_splits or (len(y) - n_pos) < n_splits:
                raise ValueError("Too few samples in one class for CV.")

            cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)
            assert self.model is not None

            acc_scores = cross_val_score(
                self.model, x_arr, y, cv=cv, scoring="accuracy"
            )
            f1_scores = cross_val_score(
                self.model, x_arr, y, cv=cv, scoring="f1"
            )
            prec_scores = cross_val_score(
                self.model, x_arr, y, cv=cv, scoring="precision"
            )
            rec_scores = cross_val_score(
                self.model, x_arr, y, cv=cv, scoring="recall"
            )

            # Brier score via manual CV (cross_val_score doesn't support it
            # directly for binary classifiers without a wrapper).
            brier_vals: list[float] = []
            for train_idx, val_idx in cv.split(x_arr, y):
                tmp = lgb.LGBMClassifier(**self.model.get_params())
                tmp.fit(x_arr[train_idx], y[train_idx])
                p = tmp.predict_proba(x_arr[val_idx])[:, 1]
                brier_vals.append(float(brier_score_loss(y[val_idx], p)))

            return {
                "accuracy": float(acc_scores.mean()),
                "precision": float(prec_scores.mean()),
                "recall": float(rec_scores.mean()),
                "f1": float(f1_scores.mean()),
                "brier": float(np.mean(brier_vals)),
            }

        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Cross-validation failed (%s); using resubstitution metrics.", exc
            )
            assert self.model is not None
            y_pred = self.model.predict(x_arr)
            proba = self.model.predict_proba(x_arr)[:, 1]
            return {
                "accuracy": float(accuracy_score(y, y_pred)),
                "precision": float(precision_score(y, y_pred, zero_division=0)),
                "recall": float(recall_score(y, y_pred, zero_division=0)),
                "f1": float(f1_score(y, y_pred, zero_division=0)),
                "brier": float(brier_score_loss(y, proba)),
            }
