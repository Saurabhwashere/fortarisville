"""
survey_runner.py — Structured survey simulation runner (no OASIS dependency).

Asks each Helix persona a direct question about the scenario, scores responses
using SSR (Semantic Similarity Rating), and aggregates numeric scores per
community. Runs all agent calls concurrently via asyncio.Semaphore(20).

Reuses: helix_sampler, llm_client, ssr_scorer, models
Does NOT import: camel, oasis
"""

import asyncio
import json
import logging
import os
from pathlib import Path
from typing import Awaitable, Callable

from backend.models.simulation import (
    SimulationConfig,
    SimulationResult,
    SimulationStatus,
)
from backend.services import helix_sampler, llm_client
from backend.services import ssr_scorer

logger = logging.getLogger(__name__)


def _projects_dir() -> Path:
    env_val = os.environ.get("DATA_PROJECTS_DIR")
    if env_val:
        return Path(env_val)
    return Path(__file__).parent.parent / "data" / "projects"


def _build_survey_question(
    scenario_summary: str,
    simulation_axes: list[str],
    round_num: int,
) -> str:
    """
    Build a survey question for a given round.

    Round 1 asks for a general reaction to the scenario.
    Subsequent rounds probe specific simulation axes in rotation.
    """
    if round_num == 1:
        return (
            f"The following scenario has been presented to you:\n\n"
            f"{scenario_summary}\n\n"
            f"Respond as yourself — in your own voice, not as an analyst. "
            f"Say clearly whether you personally support or oppose this, and why it matters to you. "
            f"Be direct and specific. 2-4 sentences."
        )

    if simulation_axes:
        axis_idx = (round_num - 2) % len(simulation_axes)
        axis = simulation_axes[axis_idx]
    else:
        axis = "the key issues at stake"

    return (
        f"Still thinking about that scenario — focus on this specific aspect:\n\n"
        f"{axis}\n\n"
        f"Does this make you more supportive or more opposed? Speak plainly, in your own voice. "
        f"2-4 sentences."
    )


async def run_survey(
    config: SimulationConfig,
    project_id: str,
    simulation_id: str,
    status_callback: Callable[[SimulationStatus], Awaitable[None]],
    scenario_summary_override: str | None = None,
) -> SimulationResult:
    """
    Execute a structured survey simulation and return the SimulationResult.

    Each persona is asked a direct question per round. Responses are scored
    with SSR and aggregated per Helix community.

    Args:
        config:                    SimulationConfig (population_size, rounds, seed_text).
        project_id:                Project whose graph.json supplies scenario context.
        simulation_id:             Unique ID for this simulation run.
        status_callback:           Async callable receiving SimulationStatus updates.
        scenario_summary_override: If provided, overrides graph.json scenario_summary.
                                   Useful for A/B comparison without rebuilding the graph.

    Returns:
        SimulationResult with SSR-scored responses and community_scores populated.
    """
    projects_dir = _projects_dir()
    project_dir = projects_dir / project_id
    project_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Load scenario context from graph.json
    # ------------------------------------------------------------------
    graph_path = project_dir / "graph.json"
    simulation_axes: list[str] = []
    scenario_summary: str = scenario_summary_override or config.seed_text

    if graph_path.exists():
        try:
            with open(graph_path, encoding="utf-8") as fh:
                graph_data = json.load(fh)
            simulation_axes = graph_data.get("simulation_axes", [])
            if not scenario_summary_override:
                scenario_summary = graph_data.get("scenario_summary", config.seed_text)
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Survey %s: could not load graph.json — using seed_text. Error: %s",
                simulation_id,
                exc,
            )

    # ------------------------------------------------------------------
    # Apply demo mode caps
    # ------------------------------------------------------------------
    effective_size = 50 if config.demo_mode else config.population_size
    effective_rounds = 3 if config.demo_mode else config.rounds

    if config.demo_mode:
        logger.info(
            "Survey %s: demo mode active — %d agents × %d rounds",
            simulation_id,
            effective_size,
            effective_rounds,
        )

    # ------------------------------------------------------------------
    # Sample personas
    # ------------------------------------------------------------------
    personas = helix_sampler.weighted_sample(effective_size)
    logger.info(
        "Survey %s: sampled %d personas across %d communities.",
        simulation_id,
        len(personas),
        len({p.extra.get("community") for p in personas if p.extra}),
    )

    # ------------------------------------------------------------------
    # Run rounds
    # ------------------------------------------------------------------
    semaphore = asyncio.Semaphore(20)
    all_raw_responses: list[dict] = []
    rounds_data: list[dict] = []

    for round_num in range(1, effective_rounds + 1):
        question = _build_survey_question(scenario_summary, simulation_axes, round_num)

        async def ask_one(persona, rnum: int = round_num, q: str = question) -> dict:
            community = (
                persona.extra.get("community", "Unknown") if persona.extra else "Unknown"
            )
            async with semaphore:
                try:
                    response = await llm_client.complete(
                        system=persona.backstory or "You are an Australian resident.",
                        user=q,
                    )
                except Exception as exc:  # noqa: BLE001
                    logger.warning(
                        "Survey %s round %d: agent failed — %s", simulation_id, rnum, exc
                    )
                    response = "[no response]"

            return {
                "type": "survey_response",
                "round": rnum,
                "community": community,
                "content": response,
            }

        round_responses: list[dict] = await asyncio.gather(
            *[ask_one(p) for p in personas]
        )

        # Batch SSR score all responses in this round
        texts = [r["content"] for r in round_responses]
        scores = ssr_scorer.score_responses_batch(texts)
        for resp, score in zip(round_responses, scores):
            resp["score"] = score

        all_raw_responses.extend(round_responses)

        # Per-community aggregation for this round
        round_community_scores = ssr_scorer.aggregate_community_scores(round_responses)

        rounds_data.append(
            {
                "round": round_num,
                "question": question,
                "agent_count": len(personas),
                "community_scores": round_community_scores,
                # Omit individual responses from rounds to keep the payload lean;
                # full responses are in raw_responses.
                "world_state": f"Survey round {round_num} of {effective_rounds} complete.",
            }
        )

        await status_callback(
            SimulationStatus(
                simulation_id=simulation_id,
                round_current=round_num,
                round_total=effective_rounds,
                agents_complete=len(personas),
                agents_total=len(personas),
                status="running" if round_num < effective_rounds else "complete",
                message=f"Survey round {round_num} of {effective_rounds} complete.",
                community_sentiment={
                    k: f"{v['mean']:.1f}/5 ({v['pct_positive']:.0f}% positive)"
                    for k, v in round_community_scores.items()
                },
            )
        )

        logger.info(
            "Survey %s: round %d/%d complete.",
            simulation_id,
            round_num,
            effective_rounds,
        )

    # ------------------------------------------------------------------
    # Final aggregation across all rounds
    # ------------------------------------------------------------------
    final_community_scores = ssr_scorer.aggregate_community_scores(all_raw_responses)
    community_breakdown = helix_sampler.get_community_breakdown(personas)

    result = SimulationResult(
        simulation_id=simulation_id,
        rounds=rounds_data,
        community_breakdown=community_breakdown,
        raw_responses=all_raw_responses,
        community_scores=final_community_scores,
        simulation_mode="survey",
    )

    # ------------------------------------------------------------------
    # Persist result
    # ------------------------------------------------------------------
    result_path = project_dir / f"{simulation_id}_result.json"
    with open(result_path, "w", encoding="utf-8") as fh:
        json.dump(result.model_dump(), fh, indent=2)

    logger.info(
        "Survey %s complete. %d responses, result saved to %s.",
        simulation_id,
        len(all_raw_responses),
        result_path,
    )
    return result
