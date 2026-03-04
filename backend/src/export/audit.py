"""Audit summary generation for the full matching pipeline run."""

from __future__ import annotations

from pathlib import Path


def generate_audit_summary(stats: dict) -> str:
    """Render a structured Markdown audit summary for a matching run.

    The summary documents every stage of the pipeline — blocking, Fellegi-
    Sunter scoring, supervised model training, and final results — so that
    the process is reproducible and auditable by stakeholders who were not
    present during the review session.

    Args:
        stats: Dictionary of pipeline statistics with the following keys:

            - ``dataset_name`` (str): name or filename of the source dataset.
            - ``total_records`` (int): number of records in the input.
            - ``candidate_pairs`` (int): pairs surviving blocking.
            - ``blocking_rules_used`` (int): number of active blocking rules.
            - ``features_computed`` (int): comparison features per pair.
            - ``fs_matches`` (int): pairs classified as matches by FS.
            - ``fs_uncertain`` (int): pairs in the uncertain FS zone.
            - ``fs_non_matches`` (int): pairs classified as non-matches by FS.
            - ``labeled_pairs`` (int): pairs reviewed by the user.
            - ``model_version`` (str | int): version tag of the trained model.
            - ``model_accuracy`` (float): accuracy on held-out labels.
            - ``model_f1`` (float): F1 score on held-out labels.
            - ``model_brier`` (float): Brier score (lower is better).
            - ``final_matches`` (int): confirmed duplicate pairs.
            - ``final_possible`` (int): uncertain pairs not yet resolved.
            - ``final_non_matches`` (int): confirmed non-duplicate pairs.
            - ``clusters_found`` (int): distinct duplicate clusters.
            - ``golden_records_generated`` (int): merged canonical records.

    Returns:
        Formatted Markdown string suitable for writing to a ``.md`` file or
        rendering in a documentation viewer.
    """
    # Derived convenience values.
    total_records: int = int(stats.get("total_records", 0))
    candidate_pairs: int = int(stats.get("candidate_pairs", 0))
    blocking_rules: int = int(stats.get("blocking_rules_used", 0))
    features_computed: int = int(stats.get("features_computed", 0))

    fs_matches: int = int(stats.get("fs_matches", 0))
    fs_uncertain: int = int(stats.get("fs_uncertain", 0))
    fs_non_matches: int = int(stats.get("fs_non_matches", 0))
    fs_total = fs_matches + fs_uncertain + fs_non_matches

    labeled_pairs: int = int(stats.get("labeled_pairs", 0))
    model_version = stats.get("model_version", "N/A")
    model_accuracy: float = float(stats.get("model_accuracy", 0.0))
    model_f1: float = float(stats.get("model_f1", 0.0))
    model_brier: float = float(stats.get("model_brier", 0.0))

    final_matches: int = int(stats.get("final_matches", 0))
    final_possible: int = int(stats.get("final_possible", 0))
    final_non_matches: int = int(stats.get("final_non_matches", 0))
    clusters_found: int = int(stats.get("clusters_found", 0))
    golden_records: int = int(stats.get("golden_records_generated", 0))

    dataset_name: str = str(stats.get("dataset_name", "unknown"))

    # Reduction ratio: how much blocking narrowed the search space.
    max_pairs = total_records * (total_records - 1) // 2 if total_records > 1 else 1
    reduction_pct = (1.0 - candidate_pairs / max_pairs) * 100.0 if max_pairs > 0 else 0.0

    lines: list[str] = [
        "# MatchCraft — Matching Run Audit Summary",
        "",
        "## Overview",
        "",
        "| Field | Value |",
        "|---|---|",
        f"| Dataset | `{dataset_name}` |",
        f"| Total records | {total_records:,} |",
        f"| Maximum possible pairs | {max_pairs:,} |",
        f"| Candidate pairs after blocking | {candidate_pairs:,} |",
        f"| Search space reduction | {reduction_pct:.1f}% |",
        f"| Comparison features per pair | {features_computed} |",
        "",
        "---",
        "",
        "## Blocking",
        "",
        f"Blocking reduced the {max_pairs:,} potential pairwise comparisons to "
        f"{candidate_pairs:,} candidate pairs — a {reduction_pct:.1f}% reduction — "
        f"using {blocking_rules} blocking rule{'s' if blocking_rules != 1 else ''}.",
        "",
        "Blocking is a coarse pre-filter: record pairs that share no blocking key "
        "are assumed to be non-matches and are never compared at the feature level. "
        "Multiple blocking rules are combined via union (a pair is a candidate if it "
        "satisfies any rule), which maximises recall at the cost of some additional "
        "comparisons.",
        "",
        f"- **Blocking rules applied**: {blocking_rules}",
        f"- **Candidate pairs generated**: {candidate_pairs:,}",
        "",
        "---",
        "",
        "## Phase 1: Fellegi-Sunter Results",
        "",
        "The Fellegi-Sunter probabilistic model scored all candidate pairs without "
        "requiring any labeled data. Match weights were estimated using the "
        "Expectation-Maximisation algorithm applied to the comparison feature "
        "distributions.",
        "",
        "| Classification | Count | Share |",
        "|---|---:|---:|",
    ]

    def _pct(n: int, total: int) -> str:
        return f"{n / total * 100:.1f}%" if total > 0 else "—"

    lines += [
        f"| High-confidence match | {fs_matches:,} | {_pct(fs_matches, fs_total)} |",
        f"| Uncertain | {fs_uncertain:,} | {_pct(fs_uncertain, fs_total)} |",
        f"| High-confidence non-match | {fs_non_matches:,} | {_pct(fs_non_matches, fs_total)} |",
        f"| **Total scored** | **{fs_total:,}** | 100% |",
        "",
        "The uncertain band — pairs whose composite score fell between the upper and "
        "lower classification thresholds — formed the primary source for the human "
        "labeling set. Clear matches and clear non-matches were also sampled to give "
        "the supervised model well-anchored training examples across the full "
        "spectrum of match quality.",
        "",
        "---",
        "",
        "## Supervised Model",
        "",
        f"**Model version**: {model_version}  ",
        f"**Training pairs labeled**: {labeled_pairs}",
        "",
        "After the user labeled the initial set, a LightGBM binary classifier was "
        "trained on the full comparison feature vectors. LightGBM was chosen because "
        "it natively handles mixed feature types (continuous similarity scores and "
        "boolean flags), captures interactions between fields, and produces "
        "well-calibrated match probabilities.",
        "",
        "### Performance metrics (held-out labels)",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Accuracy | {model_accuracy:.4f} |",
        f"| F1 score | {model_f1:.4f} |",
        f"| Brier score | {model_brier:.4f} |",
        "",
        "> **Brier score**: measures probability calibration. Lower is better; "
        "0.0 is perfect calibration.",
        "",
        "---",
        "",
        "## Final Results",
        "",
        "Classifications below reflect all human review decisions and model "
        "predictions after all refinement rounds.",
        "",
        "| Classification | Pairs |",
        "|---|---:|",
        f"| Confirmed match | {final_matches:,} |",
        f"| Possible match (unresolved) | {final_possible:,} |",
        f"| Confirmed non-match | {final_non_matches:,} |",
        "",
        "| Outcome | Count |",
        "|---|---:|",
        f"| Duplicate clusters found | {clusters_found:,} |",
        f"| Golden records generated | {golden_records:,} |",
        "",
        "---",
        "",
        "## Methodology Notes",
        "",
        "**Two-phase hybrid approach**",
        "",
        "MatchCraft combines a classical probabilistic model (Fellegi-Sunter) with a "
        "supervised gradient boosting classifier (LightGBM). The probabilistic model "
        "handles the cold start — it scores pairs without requiring any labels — and "
        "produces a ranked list used to select a small, strategically curated "
        "labeling set. The supervised model then takes over, learning field "
        "interactions and dataset-specific duplication patterns that the "
        "independence assumption of Fellegi-Sunter cannot capture.",
        "",
        "**Labeling set design**",
        "",
        "The labeling set presented to the reviewer was stratified across three "
        "score bands: high-confidence Fellegi-Sunter matches (~30%), "
        "high-confidence non-matches (~30%), and uncertain pairs (~40%). "
        "Including examples from both ends of the spectrum — not just borderline "
        "cases — gives the supervised model clear anchors for what a match and a "
        "non-match look like, which prevents it from learning only in the "
        "ambiguous middle zone.",
        "",
        "**Transitive clustering**",
        "",
        "Confirmed matches were used as edges in an undirected graph; connected "
        "components define duplicate clusters. This handles transitivity: if A "
        "matches B and B matches C, all three are grouped even if A and C were "
        "never directly compared. Clusters containing conflicting evidence "
        "(A matches B, A matches C, but B and C were scored as non-matches) "
        "are flagged for manual review.",
        "",
        "**Audit trail**",
        "",
        "All comparison feature vectors, Fellegi-Sunter scores, model probabilities, "
        "human review decisions, and golden record field selections are logged and "
        "available in the match report CSV export.",
        "",
    ]

    return "\n".join(lines)


def export_audit(stats: dict, output_path: Path) -> Path:
    """Write a Markdown audit summary to *output_path*.

    Args:
        stats: Pipeline statistics dict — see :func:`generate_audit_summary`
            for the full key specification.
        output_path: Destination ``.md`` file path. Parent directories are
            created automatically if they do not exist.

    Returns:
        Resolved *output_path* where the audit file was written.

    Raises:
        OSError: If the destination cannot be written.
    """
    dest = Path(output_path)
    dest.parent.mkdir(parents=True, exist_ok=True)

    content = generate_audit_summary(stats)
    dest.write_text(content, encoding="utf-8")
    return dest
