"""
simulation_runner.py — Core simulation orchestration.

Runs a multi-round OASIS-style population simulation:
  1. Loads GraphResult from projects/{project_id}/graph.json
  2. Samples personas via helix_sampler.weighted_sample
  3. Converts each Persona → OASISProfile in parallel
  4. Runs N rounds, calling all agents concurrently (semaphore-bounded)
  5. Summarises each round's responses into a rolling world_state
  6. Persists status and round results to disk throughout
  7. Returns a complete SimulationResult
"""

import asyncio
import json
import logging
import os
from collections import defaultdict
from pathlib import Path
from typing import Awaitable, Callable

from backend.models.simulation import (
    GraphResult,
    OASISProfile,
    SimulationConfig,
    SimulationResult,
    SimulationStatus,
)
from backend.models.persona import Persona
from backend.services import helix_sampler
from backend.services import llm_client
from backend.services.profile_generator import generate_profile
from backend.services.helix_sampler import get_community_breakdown

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Base path for persisted data
# ---------------------------------------------------------------------------

def _projects_dir() -> Path:
    """Return the base path for project data files."""
    env_val = os.environ.get("DATA_PROJECTS_DIR")
    if env_val:
        return Path(env_val)
    return Path(__file__).parent.parent / "data" / "projects"


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

_SUMMARISE_SYSTEM = (
    "You are a neutral analyst summarising a diverse group's reactions to a scenario. "
    "Be concise and objective. Capture key themes and tensions. 3-5 sentences."
)


def _build_round_prompt(
    scenario_summary: str,
    world_state: str,
    round_num: int,
    total_rounds: int,
) -> str:
    return (
        f"SCENARIO:\n{scenario_summary}\n\n"
        f"CURRENT SITUATION (Round {round_num} of {total_rounds}):\n{world_state}\n\n"
        "INSTRUCTION: Respond as your persona would to this situation. Be specific. 2-4 sentences."
    )


def _build_summarise_prompt(responses: list[str], round_num: int) -> str:
    joined = "\n".join(f"- {r}" for r in responses)
    return (
        f"Below are responses from a diverse population in Round {round_num}. "
        f"Summarise the collective reaction, key themes, and emerging tensions.\n\n"
        f"{joined}"
    )


async def _call_agent(
    profile: OASISProfile,
    round_prompt: str,
    semaphore: asyncio.Semaphore,
) -> tuple[str, str]:
    """Call a single agent. Returns (agent_id, response_text)."""
    async with semaphore:
        try:
            response = await llm_client.complete(
                system=profile.system_prompt,
                user=round_prompt,
            )
        except llm_client.LLMError as exc:
            logger.warning("Agent %s failed: %s", profile.agent_id, exc)
            response = "[no response]"
    return profile.agent_id, response


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


async def run_simulation(
    config: SimulationConfig,
    project_id: str,
    simulation_id: str,
    status_callback: Callable[[SimulationStatus], Awaitable[None]],
) -> SimulationResult:
    """
    Execute a full multi-round simulation and return the SimulationResult.

    Args:
        config: SimulationConfig with population_size, rounds, and seed_text.
        project_id: The project whose graph.json is used as the scenario.
        simulation_id: Unique identifier for this simulation run.
        status_callback: Async callable that receives SimulationStatus updates.
                         It is also responsible for writing the status JSON.

    Returns:
        SimulationResult with all round data.
    """
    projects_dir = _projects_dir()
    project_dir = projects_dir / project_id
    project_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Step 1: Load GraphResult
    # ------------------------------------------------------------------
    graph_path = project_dir / "graph.json"
    with open(graph_path, encoding="utf-8") as fh:
        graph_data = json.load(fh)
    graph = GraphResult(**graph_data)
    scenario_summary = graph.scenario_summary

    # ------------------------------------------------------------------
    # Step 2: Sample personas
    # ------------------------------------------------------------------
    personas: list[Persona] = helix_sampler.weighted_sample(config.population_size)

    # ------------------------------------------------------------------
    # Step 3: Convert each Persona → OASISProfile (parallel)
    # ------------------------------------------------------------------
    profiles: list[OASISProfile] = list(
        await asyncio.gather(*[generate_profile(p) for p in personas])
    )

    agents_total = len(profiles)

    # ------------------------------------------------------------------
    # Step 4: Semaphore for concurrent LLM calls
    # ------------------------------------------------------------------
    semaphore = asyncio.Semaphore(20)

    # ------------------------------------------------------------------
    # Step 5: Run rounds
    # ------------------------------------------------------------------
    world_state = scenario_summary  # seed for round 1
    rounds_data: list[dict] = []
    # raw_responses: list of {agent_id, round, response, community, ...}
    raw_responses_all: list[dict] = []

    for round_num in range(1, config.rounds + 1):
        round_prompt = _build_round_prompt(
            scenario_summary=scenario_summary,
            world_state=world_state,
            round_num=round_num,
            total_rounds=config.rounds,
        )

        # ------------------------------------------------------------------
        # 5b: Call all agents concurrently
        # ------------------------------------------------------------------
        agent_tasks = [
            _call_agent(profile, round_prompt, semaphore) for profile in profiles
        ]
        agent_results: list[tuple[str, str]] = list(
            await asyncio.gather(*agent_tasks)
        )

        # Build per-agent response map: agent_id → response text
        response_map: dict[str, str] = dict(agent_results)

        # Collect round raw responses with metadata
        round_raw: list[dict] = []
        # Also keep a profile lookup by agent_id
        profile_by_id = {p.agent_id: p for p in profiles}
        for agent_id, response_text in agent_results:
            p = profile_by_id[agent_id]
            entry = {
                "agent_id": agent_id,
                "round": round_num,
                "response": response_text,
                "community": p.community,
                "progressiveness": p.progressiveness,
                "spending_level": p.spending_level,
            }
            round_raw.append(entry)
            raw_responses_all.append(entry)

        # ------------------------------------------------------------------
        # 5d: Summarise all responses into new world_state
        # ------------------------------------------------------------------
        all_response_texts = [r for _, r in agent_results]
        summarise_user = _build_summarise_prompt(all_response_texts, round_num)
        agent_model = os.environ.get("AGENT_MODEL", "gpt-4o")
        world_state = await llm_client.complete(
            system=_SUMMARISE_SYSTEM,
            user=summarise_user,
            model=agent_model,
        )

        round_record = {
            "round": round_num,
            "world_state": world_state,
            "agent_count": agents_total,
            "responses": round_raw,
        }
        rounds_data.append(round_record)

        # ------------------------------------------------------------------
        # 5e: Emit status callback
        # ------------------------------------------------------------------
        sentiment: dict[str, str] = {}
        for resp in round_raw:
            community = resp.get("community", "")
            if community and community not in sentiment and resp.get("response"):
                sentiment[community] = resp["response"][:200]

        status = SimulationStatus(
            simulation_id=simulation_id,
            round_current=round_num,
            round_total=config.rounds,
            agents_complete=agents_total,
            agents_total=agents_total,
            status="running" if round_num < config.rounds else "complete",
            message=world_state[:200],
            community_sentiment=sentiment if sentiment else None,
        )
        await status_callback(status)

        # ------------------------------------------------------------------
        # 5f: Persist round results
        # ------------------------------------------------------------------
        round_path = project_dir / f"{simulation_id}_round_{round_num}.json"
        with open(round_path, "w", encoding="utf-8") as fh:
            json.dump(round_record, fh, indent=2)

        logger.info(
            "Simulation %s: round %d/%d complete.",
            simulation_id,
            round_num,
            config.rounds,
        )

    # ------------------------------------------------------------------
    # Step 6: Build SimulationResult with community_breakdown
    # ------------------------------------------------------------------
    community_breakdown = get_community_breakdown(personas)

    result = SimulationResult(
        simulation_id=simulation_id,
        rounds=rounds_data,
        community_breakdown=community_breakdown,
        raw_responses=raw_responses_all,
    )

    # ------------------------------------------------------------------
    # Step 7: Save result
    # ------------------------------------------------------------------
    result_path = project_dir / f"{simulation_id}_result.json"
    with open(result_path, "w", encoding="utf-8") as fh:
        json.dump(result.model_dump(), fh, indent=2)

    logger.info("Simulation %s complete. Result saved to %s.", simulation_id, result_path)
    return result
