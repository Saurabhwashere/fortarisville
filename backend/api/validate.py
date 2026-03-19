"""
validate.py — Validation endpoint for comparing Fortarisville predictions to real data.

Accepts benchmark data (community-level mean scores from a real survey) alongside
an existing simulation result, and computes Pearson r and RMSE.

This directly answers the "how do you prove it works?" question.

Route:
  POST /api/validate
"""

import json
import logging
import math
import os
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter()

HELIX_COMMUNITIES = [
    "Leading Lifestyles",
    "Metrotechs",
    "Aspirationals",
    "Hearth and Home",
    "Doing Fine",
    "Fair Go",
]


def _projects_dir() -> Path:
    env_val = os.environ.get("DATA_PROJECTS_DIR")
    if env_val:
        return Path(env_val)
    return Path(__file__).parent.parent / "data" / "projects"


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------


class BenchmarkEntry(BaseModel):
    community: str
    mean_score: float  # on 1–5 scale


class ValidateRequest(BaseModel):
    simulation_id: str
    project_id: str
    benchmark: list[BenchmarkEntry]  # one entry per community with real survey scores


class CommunityComparison(BaseModel):
    community: str
    predicted: float
    actual: float
    delta: float


class ValidateResult(BaseModel):
    pearson_r: float
    rmse: float
    n_communities: int
    community_comparison: list[CommunityComparison]
    interpretation: str


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _pearson_r(xs: list[float], ys: list[float]) -> float:
    """Compute Pearson r between two equal-length lists."""
    n = len(xs)
    if n < 2:
        return 0.0
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    num = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    den_x = math.sqrt(sum((x - mean_x) ** 2 for x in xs))
    den_y = math.sqrt(sum((y - mean_y) ** 2 for y in ys))
    if den_x == 0 or den_y == 0:
        return 0.0
    return round(num / (den_x * den_y), 4)


def _rmse(predicted: list[float], actual: list[float]) -> float:
    """Compute Root Mean Squared Error."""
    n = len(predicted)
    if n == 0:
        return 0.0
    return round(math.sqrt(sum((p - a) ** 2 for p, a in zip(predicted, actual)) / n), 4)


def _interpret(pearson_r: float) -> str:
    abs_r = abs(pearson_r)
    if abs_r >= 0.9:
        return f"Excellent correlation (r={pearson_r:.3f}). Predictions align very closely with real survey data."
    elif abs_r >= 0.7:
        return f"Good correlation (r={pearson_r:.3f}). Predictions are broadly accurate across communities."
    elif abs_r >= 0.5:
        return f"Moderate correlation (r={pearson_r:.3f}). Predictions capture overall direction but diverge on some communities."
    else:
        return f"Weak correlation (r={pearson_r:.3f}). Review persona grounding and scenario framing before presenting externally."


# ---------------------------------------------------------------------------
# POST /api/validate
# ---------------------------------------------------------------------------


@router.post("", response_model=ValidateResult)
async def validate_simulation(body: ValidateRequest):
    """
    Compare a completed simulation's community_scores to real benchmark data.

    The benchmark should contain one entry per Helix community with the mean
    score from a real survey (on a 1–5 scale). Fortarisville's SSR-derived
    predictions are compared to these real scores.

    Returns Pearson r, RMSE, and a community-level comparison table.
    """
    project_dir = _projects_dir() / body.project_id
    result_path = project_dir / f"{body.simulation_id}_result.json"

    if not result_path.exists():
        raise HTTPException(
            status_code=404,
            detail=f"Simulation result not found: {body.simulation_id}",
        )

    try:
        with open(result_path, encoding="utf-8") as fh:
            sim_data = json.load(fh)
    except (json.JSONDecodeError, OSError) as exc:
        raise HTTPException(status_code=500, detail=f"Failed to read result: {exc}") from exc

    community_scores: dict = sim_data.get("community_scores") or {}

    if not community_scores:
        raise HTTPException(
            status_code=422,
            detail=(
                "This simulation has no SSR community_scores. "
                "Re-run with simulation_mode='survey' or 'full' to generate scores."
            ),
        )

    # Build benchmark dict
    benchmark: dict[str, float] = {e.community: e.mean_score for e in body.benchmark}

    # Match communities present in both
    matched_communities = [
        c for c in HELIX_COMMUNITIES
        if c in community_scores and c in benchmark
    ]

    if len(matched_communities) < 2:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Need at least 2 matching communities. Found: {matched_communities}. "
                f"Simulation has: {list(community_scores.keys())}. "
                f"Benchmark has: {list(benchmark.keys())}."
            ),
        )

    predicted_scores = [community_scores[c]["mean"] for c in matched_communities]
    actual_scores = [benchmark[c] for c in matched_communities]

    r = _pearson_r(predicted_scores, actual_scores)
    rmse = _rmse(predicted_scores, actual_scores)

    comparisons = [
        CommunityComparison(
            community=c,
            predicted=round(community_scores[c]["mean"], 3),
            actual=round(benchmark[c], 3),
            delta=round(community_scores[c]["mean"] - benchmark[c], 3),
        )
        for c in matched_communities
    ]
    # Sort by absolute delta
    comparisons.sort(key=lambda x: abs(x.delta), reverse=True)

    return ValidateResult(
        pearson_r=r,
        rmse=rmse,
        n_communities=len(matched_communities),
        community_comparison=comparisons,
        interpretation=_interpret(r),
    )
