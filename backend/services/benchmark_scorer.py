"""
benchmark_scorer.py — Compare simulation predictions against benchmark real outcomes.

Computes per-community MAE and an overall accuracy percentage.
Provides confidence bands: Strong match (< 0.5 MAE), Directional (0.5-1.0), Divergent (> 1.0).
"""

import logging
import math
from typing import NamedTuple

logger = logging.getLogger(__name__)


class CommunityComparison(NamedTuple):
    community: str
    predicted_mean: float
    actual_mean: float
    predicted_pct_positive: float
    actual_pct_positive: float
    mae: float
    match_band: str  # "Strong match" | "Directional" | "Divergent"


class BenchmarkComparison(NamedTuple):
    overall_mae: float
    accuracy_pct: float  # % of communities in "Strong match" or "Directional"
    communities: list[CommunityComparison]
    summary: str


def _match_band(mae: float) -> str:
    if mae < 0.5:
        return "Strong match"
    if mae <= 1.0:
        return "Directional"
    return "Divergent"


def compare(
    simulation_community_scores: dict,
    benchmark_real_outcome: dict,
) -> BenchmarkComparison:
    """
    Compare simulation predictions against benchmark real outcomes.

    Args:
        simulation_community_scores: {community: {mean, pct_positive, ...}}
            (CommunityScore dicts from SimulationResult.community_scores)
        benchmark_real_outcome: benchmark['real_outcome'] dict with
            community_sentiments: {community: {mean_1to5, pct_positive}}

    Returns:
        BenchmarkComparison with per-community and overall metrics.
    """
    real_sentiments = benchmark_real_outcome.get("community_sentiments", {})
    comparisons: list[CommunityComparison] = []
    total_mae = 0.0
    count = 0

    for community, real_data in real_sentiments.items():
        real_mean = float(real_data.get("mean_1to5", 3.0))
        real_pct = float(real_data.get("pct_positive", 50.0))

        sim_data = simulation_community_scores.get(community, {})
        if isinstance(sim_data, dict):
            pred_mean = float(sim_data.get("mean", 3.0))
            pred_pct = float(sim_data.get("pct_positive", 50.0))
        else:
            pred_mean = 3.0
            pred_pct = 50.0

        mae = abs(pred_mean - real_mean)
        band = _match_band(mae)

        comparisons.append(CommunityComparison(
            community=community,
            predicted_mean=round(pred_mean, 2),
            actual_mean=round(real_mean, 2),
            predicted_pct_positive=round(pred_pct, 1),
            actual_pct_positive=round(real_pct, 1),
            mae=round(mae, 3),
            match_band=band,
        ))

        total_mae += mae
        count += 1

    if count == 0:
        return BenchmarkComparison(
            overall_mae=0.0,
            accuracy_pct=0.0,
            communities=[],
            summary="No community data available for comparison.",
        )

    overall_mae = round(total_mae / count, 3)
    strong_or_directional = sum(
        1 for c in comparisons
        if c.match_band in ("Strong match", "Directional")
    )
    accuracy_pct = round((strong_or_directional / count) * 100, 1)

    summary_parts = []
    if accuracy_pct >= 80:
        summary_parts.append(f"Strong predictive performance: {accuracy_pct}% of communities matched within directional range.")
    elif accuracy_pct >= 50:
        summary_parts.append(f"Moderate predictive performance: {accuracy_pct}% of communities matched directionally.")
    else:
        summary_parts.append(f"Limited predictive match: {accuracy_pct}% of communities matched directionally.")

    # Find biggest shift community
    if comparisons:
        most_accurate = min(comparisons, key=lambda c: c.mae)
        most_divergent = max(comparisons, key=lambda c: c.mae)
        summary_parts.append(
            f"Best match: {most_accurate.community} (Δ{most_accurate.mae:.2f}). "
            f"Largest divergence: {most_divergent.community} (Δ{most_divergent.mae:.2f})."
        )

    return BenchmarkComparison(
        overall_mae=overall_mae,
        accuracy_pct=accuracy_pct,
        communities=comparisons,
        summary=" ".join(summary_parts),
    )
