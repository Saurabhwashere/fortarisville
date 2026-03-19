"""
benchmarks.py — Benchmark library endpoints for validation mode.

GET  /api/benchmarks        — list all available benchmarks
GET  /api/benchmarks/{id}   — get a specific benchmark by id
POST /api/benchmarks/{id}/compare — compare simulation scores vs benchmark
"""

import json
import logging
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.services.benchmark_scorer import compare

logger = logging.getLogger(__name__)
router = APIRouter()

_BENCHMARKS_DIR = Path(__file__).parent.parent / "data" / "benchmarks"


def _load_benchmark(benchmark_id: str) -> dict:
    path = _BENCHMARKS_DIR / f"{benchmark_id}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Benchmark '{benchmark_id}' not found.")
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _list_benchmarks() -> list[dict]:
    benchmarks = []
    if _BENCHMARKS_DIR.exists():
        for f in sorted(_BENCHMARKS_DIR.glob("*.json")):
            try:
                with open(f, encoding="utf-8") as fh:
                    data = json.load(fh)
                    # Return summary without full real_outcome data
                    benchmarks.append({
                        "id": data["id"],
                        "title": data["title"],
                        "description": data["description"],
                        "category": data.get("category", ""),
                        "date": data.get("date", ""),
                        "data_source": data.get("data_source", ""),
                        "scenario_text": data.get("scenario_text", ""),
                    })
            except Exception as exc:
                logger.warning("Could not load benchmark file %s: %s", f, exc)
    return benchmarks


@router.get("")
async def list_benchmarks():
    """Return all available benchmarks."""
    return {"benchmarks": _list_benchmarks()}


@router.get("/{benchmark_id}")
async def get_benchmark(benchmark_id: str):
    """Return a specific benchmark including its real_outcome data."""
    return _load_benchmark(benchmark_id)


class CompareRequest(BaseModel):
    simulation_community_scores: dict  # {community: {mean, pct_positive, std_dev, count, ...}}


@router.post("/{benchmark_id}/compare")
async def compare_benchmark(benchmark_id: str, body: CompareRequest):
    """
    Compare simulation predictions against a benchmark's real outcome.

    Returns per-community MAE, match bands, overall accuracy %, and summary.
    """
    benchmark = _load_benchmark(benchmark_id)
    real_outcome = benchmark.get("real_outcome", {})

    comparison = compare(
        simulation_community_scores=body.simulation_community_scores,
        benchmark_real_outcome=real_outcome,
    )

    return {
        "benchmark_id": benchmark_id,
        "benchmark_title": benchmark.get("title", ""),
        "overall_mae": comparison.overall_mae,
        "accuracy_pct": comparison.accuracy_pct,
        "summary": comparison.summary,
        "communities": [
            {
                "community": c.community,
                "predicted_mean": c.predicted_mean,
                "actual_mean": c.actual_mean,
                "predicted_pct_positive": c.predicted_pct_positive,
                "actual_pct_positive": c.actual_pct_positive,
                "mae": c.mae,
                "match_band": c.match_band,
            }
            for c in comparison.communities
        ],
    }
