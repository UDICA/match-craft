import logging
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class EMResult:
    """Result of EM estimation of m and u probabilities."""

    m_probs: dict[str, float] = field(default_factory=dict)
    u_probs: dict[str, float] = field(default_factory=dict)
    p_match: float = 0.0
    iterations: int = 0
    converged: bool = False


def estimate_m_u_probabilities(
    feature_matrix: pd.DataFrame,
    agreement_threshold: float = 0.85,
    max_iterations: int = 100,
    convergence_threshold: float = 1e-6,
    initial_p_match: float = 0.05,
) -> EMResult:
    """Estimate m and u probabilities using the EM algorithm.

    Discretizes continuous similarity features into agree/disagree
    at the given threshold, then runs EM to estimate:
    - m_j: P(feature j agrees | pair is a match)
    - u_j: P(feature j agrees | pair is NOT a match)
    - p: prior probability of a match

    Args:
        feature_matrix: DataFrame with one row per pair, columns are
            feature values (floats, ints, bools).
        agreement_threshold: Threshold above which a continuous feature
            is considered "agreeing".
        max_iterations: Maximum EM iterations.
        convergence_threshold: Stop when log-likelihood change is below
            this.
        initial_p_match: Initial estimate of the match proportion.
    """
    # Select features suitable for EM (skip missing flags, cross-field)
    skip_suffixes = (
        "_either_missing", "num_fields_", "any_field_",
        "all_fields_",
    )
    feature_cols = [
        c for c in feature_matrix.columns
        if not any(c.endswith(s) or c.startswith(s) for s in skip_suffixes)
    ]

    if not feature_cols:
        return EMResult()

    n_pairs = len(feature_matrix)
    n_features = len(feature_cols)

    # Discretize: agree (1) or disagree (0)
    gamma = np.zeros((n_pairs, n_features), dtype=np.float64)
    for j, col in enumerate(feature_cols):
        vals = feature_matrix[col].values
        for i in range(n_pairs):
            v = vals[i]
            if v is None or (isinstance(v, float) and np.isnan(v)):
                gamma[i, j] = 0.0
            elif isinstance(v, bool):
                gamma[i, j] = 1.0 if v else 0.0
            elif isinstance(v, (int, float)):
                gamma[i, j] = 1.0 if v >= agreement_threshold else 0.0
            else:
                gamma[i, j] = 0.0

    # Initialize parameters
    p = initial_p_match
    m = np.full(n_features, 0.9)
    u = np.full(n_features, 0.1)

    # Also estimate u from value frequencies as a cross-check
    u_freq = _estimate_u_from_frequencies(gamma)
    # Blend frequency-based u into initial u estimate
    for j in range(n_features):
        if u_freq[j] > 0:
            u[j] = u_freq[j]

    prev_ll = -np.inf
    result = EMResult()

    for iteration in range(max_iterations):
        # E-step: compute P(match | pair, params) for each pair
        w_match = np.zeros(n_pairs)
        w_non_match = np.zeros(n_pairs)

        for i in range(n_pairs):
            log_match = np.log(p + 1e-15)
            log_non_match = np.log(1 - p + 1e-15)

            for j in range(n_features):
                if gamma[i, j] > 0.5:  # agrees
                    log_match += np.log(m[j] + 1e-15)
                    log_non_match += np.log(u[j] + 1e-15)
                else:  # disagrees
                    log_match += np.log(1 - m[j] + 1e-15)
                    log_non_match += np.log(1 - u[j] + 1e-15)

            # Normalize using log-sum-exp for numerical stability
            max_log = max(log_match, log_non_match)
            denom = max_log + np.log(
                np.exp(log_match - max_log)
                + np.exp(log_non_match - max_log)
            )
            w_match[i] = np.exp(log_match - denom)
            w_non_match[i] = np.exp(log_non_match - denom)

        # M-step: update parameters
        sum_w_match = w_match.sum()
        sum_w_non_match = w_non_match.sum()

        p = sum_w_match / n_pairs

        for j in range(n_features):
            agree_match = (gamma[:, j] * w_match).sum()
            agree_non_match = (gamma[:, j] * w_non_match).sum()

            m[j] = np.clip(
                agree_match / (sum_w_match + 1e-15),
                0.01, 0.99,
            )
            u[j] = np.clip(
                agree_non_match / (sum_w_non_match + 1e-15),
                0.001, 0.99,
            )

        # Compute log-likelihood for convergence check
        ll = 0.0
        for i in range(n_pairs):
            log_match = np.log(p + 1e-15)
            log_non_match = np.log(1 - p + 1e-15)
            for j in range(n_features):
                if gamma[i, j] > 0.5:
                    log_match += np.log(m[j] + 1e-15)
                    log_non_match += np.log(u[j] + 1e-15)
                else:
                    log_match += np.log(1 - m[j] + 1e-15)
                    log_non_match += np.log(1 - u[j] + 1e-15)
            max_log = max(log_match, log_non_match)
            ll += max_log + np.log(
                np.exp(log_match - max_log)
                + np.exp(log_non_match - max_log),
            )

        if abs(ll - prev_ll) < convergence_threshold:
            result.converged = True
            result.iterations = iteration + 1
            break
        prev_ll = ll

    if not result.converged:
        result.iterations = max_iterations

    result.p_match = float(p)
    result.m_probs = {
        feature_cols[j]: float(m[j]) for j in range(n_features)
    }
    result.u_probs = {
        feature_cols[j]: float(u[j]) for j in range(n_features)
    }

    logger.info(
        "EM converged=%s after %d iterations, p_match=%.4f",
        result.converged, result.iterations, result.p_match,
    )

    return result


def _estimate_u_from_frequencies(
    gamma: np.ndarray,
) -> np.ndarray:
    """Estimate u probabilities from agreement frequencies.

    Under the assumption that most pairs are non-matches, the raw
    agreement rate approximates u.
    """
    n_pairs = gamma.shape[0]
    if n_pairs == 0:
        return np.zeros(gamma.shape[1])
    return gamma.sum(axis=0) / n_pairs
