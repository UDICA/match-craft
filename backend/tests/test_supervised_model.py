import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.matching.supervised.model import MatchClassifier


def _make_training_data(n_match=30, n_non=30):
    """Create synthetic training data where matches have high similarity."""
    rng = np.random.RandomState(42)

    rows = []
    labels = []
    for _ in range(n_match):
        rows.append({
            "name_jaro_winkler": rng.uniform(0.8, 1.0),
            "name_exact": rng.choice([True, False], p=[0.4, 0.6]),
            "email_exact": rng.choice([True, False], p=[0.5, 0.5]),
            "phone_digit_overlap": rng.uniform(0.7, 1.0),
            "city_exact": rng.choice([True, False], p=[0.6, 0.4]),
        })
        labels.append(1)
    for _ in range(n_non):
        rows.append({
            "name_jaro_winkler": rng.uniform(0.0, 0.5),
            "name_exact": False,
            "email_exact": rng.choice([True, False], p=[0.05, 0.95]),
            "phone_digit_overlap": rng.uniform(0.0, 0.4),
            "city_exact": rng.choice([True, False], p=[0.2, 0.8]),
        })
        labels.append(0)

    return pd.DataFrame(rows), np.array(labels)


def test_train_and_predict():
    """Classifier trains and predicts probabilities."""
    features, y = _make_training_data()
    clf = MatchClassifier()
    metrics = clf.train(features, y)

    assert "accuracy" in metrics
    assert "f1" in metrics
    assert "brier" in metrics
    assert metrics["accuracy"] > 0.5

    probas = clf.predict_proba(features)
    assert len(probas) == len(features)
    assert all(0 <= p <= 1 for p in probas)


def test_classify_buckets():
    """classify() produces the right labels based on thresholds."""
    clf = MatchClassifier()
    probas = np.array([0.95, 0.50, 0.10, 0.85, 0.30])
    result = clf.classify(probas, upper_threshold=0.85, lower_threshold=0.30)

    assert result == ["match", "possible", "non_match", "match", "non_match"]


def test_classify_threshold_validation():
    """classify() rejects lower >= upper threshold."""
    clf = MatchClassifier()
    with pytest.raises(ValueError, match="lower_threshold"):
        clf.classify(np.array([0.5]), upper_threshold=0.5, lower_threshold=0.5)


def test_serialize_deserialize():
    """Model round-trips through serialization."""
    features, y = _make_training_data()
    clf = MatchClassifier()
    clf.train(features, y)

    with tempfile.TemporaryDirectory() as tmpdir:
        path = Path(tmpdir) / "test_model.pkl"
        clf.serialize(path)
        assert path.exists()

        loaded = MatchClassifier.deserialize(path)
        assert loaded.feature_names == clf.feature_names

        # Predictions should match
        orig_probas = clf.predict_proba(features)
        loaded_probas = loaded.predict_proba(features)
        np.testing.assert_array_almost_equal(orig_probas, loaded_probas)


def test_train_too_few_samples():
    """Training with fewer than MIN_TRAINING_SAMPLES raises ValueError."""
    features = pd.DataFrame({"a": [0.5, 0.6], "b": [True, False]})
    y = np.array([1, 0])

    clf = MatchClassifier()
    with pytest.raises(ValueError, match="at least"):
        clf.train(features, y)


def test_train_length_mismatch():
    """Training with mismatched X/y lengths raises ValueError."""
    features = pd.DataFrame({"a": [0.5] * 20})
    y = np.array([1] * 10)

    clf = MatchClassifier()
    with pytest.raises(ValueError, match="must match"):
        clf.train(features, y)


def test_predict_before_train():
    """Calling predict_proba before training raises RuntimeError."""
    clf = MatchClassifier()
    features = pd.DataFrame({"a": [0.5]})
    with pytest.raises(RuntimeError, match="not been trained"):
        clf.predict_proba(features)


def test_serialize_before_train():
    """Serializing before training raises RuntimeError."""
    clf = MatchClassifier()
    with tempfile.TemporaryDirectory() as tmpdir:
        with pytest.raises(RuntimeError, match="untrained"):
            clf.serialize(Path(tmpdir) / "model.pkl")


def test_feature_names_preserved():
    """Feature names are stored after training."""
    features, y = _make_training_data()
    clf = MatchClassifier()
    clf.train(features, y)

    assert clf.feature_names == list(features.columns)


def test_metrics_reasonable():
    """With well-separated data, metrics should be good."""
    features, y = _make_training_data(n_match=50, n_non=50)
    clf = MatchClassifier()
    metrics = clf.train(features, y)

    # With synthetic well-separated data, should get decent scores
    assert metrics["accuracy"] >= 0.6
    assert metrics["f1"] >= 0.5
    assert metrics["brier"] <= 0.5
