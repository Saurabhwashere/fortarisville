"""
oasis_simulation_runner.py — OASIS-based simulation runner.

Replaces simulation_runner.py (kept as simulation_runner_v1.py).
Uses camel-ai[oasis] for a proper Reddit-style social simulation where
agents post, comment, like, and follow each other over multiple rounds.
Zep provides optional world knowledge context for the seed post.

Public API is identical to simulation_runner.run_simulation so the API
layer (simulations.py) needs zero changes.
"""

import asyncio
import json
import logging
import os
import sqlite3
from pathlib import Path
from typing import Awaitable, Callable

from backend.models.simulation import (
    GraphResult,
    SimulationConfig,
    SimulationResult,
    SimulationStatus,
)
from backend.models.persona import Persona
from backend.services import helix_sampler
from backend.services import helix_to_oasis
from backend.services.helix_sampler import get_community_breakdown
from backend.services.zep_graph_memory_updater import (
    update_graph_from_round,
    write_simulation_summary,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Base path for persisted data
# ---------------------------------------------------------------------------


def _projects_dir() -> Path:
    env_val = os.environ.get("DATA_PROJECTS_DIR")
    if env_val:
        return Path(env_val)
    return Path(__file__).parent.parent / "data" / "projects"


# ---------------------------------------------------------------------------
# Active node detection
# ---------------------------------------------------------------------------


async def _get_active_nodes(
    db_path: str,
    graph_entities: list,
) -> list[str]:
    """
    Query the OASIS SQLite `post` table for all content so far.
    Return slugified ids of graph entities whose names appear in those posts.
    """
    from backend.services.zep_entity_reader import _slugify

    entity_names: dict[str, str] = {
        e["name"].lower(): _slugify(e["name"])
        for e in graph_entities
        if e.get("name")
    }

    try:
        conn = sqlite3.connect(db_path)
        try:
            cursor = conn.execute(
                "SELECT content FROM post ORDER BY id DESC LIMIT 500"
            )
            posts = [row[0].lower() for row in cursor.fetchall() if row[0]]
        finally:
            conn.close()

        if not posts:
            return []

        combined = " ".join(posts)
        active: set[str] = set()
        for name_lower, slug in entity_names.items():
            if name_lower in combined:
                active.add(slug)

        return list(active)

    except Exception:  # noqa: BLE001
        return []


# ---------------------------------------------------------------------------
# SQLite extraction helpers
# ---------------------------------------------------------------------------


def _apply_ssr_scores(result: SimulationResult) -> SimulationResult:
    """
    Batch-score all raw_responses with SSR and compute community_scores.

    Returns a new SimulationResult with 'score' added to each raw_response
    and 'community_scores' populated.
    """
    from backend.services import ssr_scorer

    texts = [r.get("content", "") for r in result.raw_responses]
    scores = ssr_scorer.score_responses_batch(texts)

    scored_responses = [
        {**r, "score": s} for r, s in zip(result.raw_responses, scores)
    ]
    community_scores = ssr_scorer.aggregate_community_scores(scored_responses)

    return result.model_copy(
        update={
            "raw_responses": scored_responses,
            "community_scores": community_scores,
            "simulation_mode": "social",
        }
    )


def _extract_results_from_db(
    db_path: Path,
    simulation_id: str,
    profiles: list[dict],
    personas: list[Persona],
) -> SimulationResult:
    """
    Query the OASIS SQLite database to build a SimulationResult.

    OASIS agent indices map 1:1 to the order of profiles in the profile list.
    """
    # Build a mapping from agent_index (0-based) → community name
    community_by_index: dict[int, str] = {}
    for idx, persona in enumerate(personas):
        community = ""
        if persona.extra:
            community = persona.extra.get("community", "")
        community_by_index[idx] = community

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        cursor = conn.cursor()

        # ------------------------------------------------------------------
        # Posts
        # ------------------------------------------------------------------
        raw_responses: list[dict] = []
        try:
            cursor.execute(
                "SELECT id, agent_id, content, created_at, num_likes, num_dislikes "
                "FROM post ORDER BY created_at"
            )
            posts = cursor.fetchall()
        except sqlite3.OperationalError:
            posts = []

        for post in posts:
            agent_idx = post["agent_id"]
            community = community_by_index.get(agent_idx, "Unknown")
            raw_responses.append(
                {
                    "type": "post",
                    "id": post["id"],
                    "agent_id": agent_idx,
                    "content": post["content"],
                    "created_at": post["created_at"],
                    "num_likes": post["num_likes"] or 0,
                    "num_dislikes": post["num_dislikes"] or 0,
                    "community": community,
                }
            )

        # ------------------------------------------------------------------
        # Comments
        # ------------------------------------------------------------------
        try:
            cursor.execute(
                "SELECT id, post_id, agent_id, content, num_likes "
                "FROM comment ORDER BY id"
            )
            comments = cursor.fetchall()
        except sqlite3.OperationalError:
            comments = []

        for comment in comments:
            agent_idx = comment["agent_id"]
            community = community_by_index.get(agent_idx, "Unknown")
            raw_responses.append(
                {
                    "type": "comment",
                    "id": comment["id"],
                    "post_id": comment["post_id"],
                    "agent_id": agent_idx,
                    "content": comment["content"],
                    "num_likes": comment["num_likes"] or 0,
                    "community": community,
                }
            )

    finally:
        conn.close()

    # ------------------------------------------------------------------
    # Community breakdown
    # ------------------------------------------------------------------
    community_breakdown = get_community_breakdown(personas)

    # ------------------------------------------------------------------
    # Organise into rounds (posts from seed round 0, then round 1+)
    # ------------------------------------------------------------------
    rounds_data: list[dict] = [
        {
            "round": 0,
            "world_state": "Seed post injected.",
            "agent_count": len(profiles),
            "responses": [r for r in raw_responses if r.get("type") == "post"],
        }
    ]

    return SimulationResult(
        simulation_id=simulation_id,
        rounds=rounds_data,
        community_breakdown=community_breakdown,
        raw_responses=raw_responses,
    )


# ---------------------------------------------------------------------------
# Key theme extraction
# ---------------------------------------------------------------------------


def _extract_key_themes(result: SimulationResult) -> list[str]:
    """
    Extract recurring words from raw responses as rough key themes.
    Used for the Zep simulation summary.
    """
    import re
    from collections import Counter

    STOPWORDS = {
        "the", "a", "an", "is", "are", "was", "were",
        "i", "we", "they", "it", "this", "that", "and",
        "or", "but", "in", "on", "at", "to", "for",
        "of", "with", "as", "be", "have", "has", "not",
        "my", "our", "their", "will", "would", "could",
        "should", "about", "think", "feel", "believe",
    }

    words = []
    for response in (result.raw_responses or [])[:200]:
        content = (
            response.get("content", "")
            if isinstance(response, dict)
            else str(response)
        )
        words.extend(
            w.lower()
            for w in re.findall(r'\b[a-z]{4,}\b', content)
            if w.lower() not in STOPWORDS
        )

    counter = Counter(words)
    return [word for word, _ in counter.most_common(15)]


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
    Execute a full multi-round OASIS simulation and return the SimulationResult.

    Signature is identical to simulation_runner.run_simulation so the API
    layer needs zero changes.

    Args:
        config:            SimulationConfig with population_size, rounds, seed_text.
        project_id:        The project whose graph.json is used as the scenario.
        simulation_id:     Unique identifier for this simulation run.
        status_callback:   Async callable that receives SimulationStatus updates.
                           It is also responsible for writing the status JSON.

    Returns:
        SimulationResult with all interaction data from the OASIS environment.
    """
    projects_dir = _projects_dir()
    project_dir = projects_dir / project_id
    project_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Apply demo mode caps
    # ------------------------------------------------------------------
    effective_size = 50 if config.demo_mode else config.population_size
    effective_rounds = 3 if config.demo_mode else config.rounds
    if config.demo_mode:
        logger.info(
            "Simulation %s: demo mode — capping to %d agents × %d rounds.",
            simulation_id,
            effective_size,
            effective_rounds,
        )

    # ------------------------------------------------------------------
    # Step 1: Convert personas → OASIS profiles, save to disk
    # ------------------------------------------------------------------
    personas: list[Persona] = helix_sampler.weighted_sample(effective_size)
    profiles: list[dict] = helix_to_oasis.convert_to_oasis_profiles(personas)
    profiles_path = project_dir / "oasis_profiles.json"
    helix_to_oasis.save_oasis_profiles(profiles, str(profiles_path))
    logger.info(
        "Simulation %s: saved %d OASIS profiles to %s",
        simulation_id,
        len(profiles),
        profiles_path,
    )

    # ------------------------------------------------------------------
    # Step 2: Load GraphResult
    # ------------------------------------------------------------------
    graph_path = project_dir / "graph.json"
    with open(graph_path, encoding="utf-8") as fh:
        graph_data = json.load(fh)
    graph = GraphResult(**graph_data)

    # ------------------------------------------------------------------
    # Step 3: Create OpenAI model for OASIS
    # ------------------------------------------------------------------
    from camel.models import ModelFactory
    from camel.types import ModelPlatformType

    openai_model = ModelFactory.create(
        model_platform=ModelPlatformType.OPENAI,
        model_type=os.environ.get("AGENT_MODEL", "gpt-4o"),
    )

    # ------------------------------------------------------------------
    # Step 4: Build agent graph
    # ------------------------------------------------------------------
    from oasis import generate_reddit_agent_graph, ActionType

    agent_graph = await generate_reddit_agent_graph(
        profile_path=str(profiles_path),
        model=openai_model,
        available_actions=[
            ActionType.CREATE_POST,
            ActionType.CREATE_COMMENT,
            ActionType.LIKE_POST,
            ActionType.DISLIKE_POST,
            ActionType.LIKE_COMMENT,
            ActionType.DISLIKE_COMMENT,
            ActionType.FOLLOW,
            ActionType.SEARCH_POSTS,
            ActionType.TREND,
            ActionType.REFRESH,
            ActionType.DO_NOTHING,
        ],
    )

    # ------------------------------------------------------------------
    # Step 5: Create OASIS environment
    # ------------------------------------------------------------------
    import oasis
    from oasis import ManualAction, LLMAction

    db_path = project_dir / f"{simulation_id}.db"
    env = oasis.make(
        agent_graph=agent_graph,
        platform=oasis.DefaultPlatformType.REDDIT,
        database_path=str(db_path),
    )

    # ------------------------------------------------------------------
    # Step 6: Optionally enrich seed post with Zep world context
    # ------------------------------------------------------------------
    seed_content = graph.scenario_summary
    try:
        from backend.services import graph_builder
        context = await graph_builder.get_scenario_context(
            project_id, "key tensions and stakeholders in this scenario"
        )
        if context:
            seed_content = f"{graph.scenario_summary}\n\nContext: {context}"
            logger.info("Simulation %s: seed post enriched with Zep context.", simulation_id)
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Simulation %s: Zep context enrichment failed — using bare scenario summary. Error: %s",
            simulation_id,
            exc,
        )

    # ------------------------------------------------------------------
    # Step 7: Run rounds
    # ------------------------------------------------------------------
    await env.reset()

    # Inject seed post from agent 0
    seed_actions = {
        env.agent_graph.get_agent(0): ManualAction(
            action_type=ActionType.CREATE_POST,
            action_args={"content": seed_content},
        )
    }
    await env.step(seed_actions)

    await status_callback(
        SimulationStatus(
            simulation_id=simulation_id,
            round_current=0,
            round_total=config.rounds,
            agents_complete=0,
            agents_total=len(profiles),
            status="running",
            message="Seed post created.",
        )
    )

    # High-water marks for Zep memory updater
    # Tracks which OASIS db rows have already been fed to Zep
    last_post_id = 0
    last_comment_id = 0

    for round_num in range(1, effective_rounds + 1):
        llm_actions = {
            agent: LLMAction() for _, agent in env.agent_graph.get_agents()
        }
        await env.step(llm_actions)

        active_nodes = await _get_active_nodes(
            str(db_path), graph_data.get("entities", [])
        )

        await status_callback(
            SimulationStatus(
                simulation_id=simulation_id,
                round_current=round_num,
                round_total=effective_rounds,
                agents_complete=len(profiles),
                agents_total=len(profiles),
                status="running" if round_num < effective_rounds else "complete",
                message=f"Round {round_num} of {effective_rounds} complete.",
                active_nodes=active_nodes,
            )
        )

        logger.info(
            "Simulation %s: round %d/%d complete.",
            simulation_id,
            round_num,
            effective_rounds,
        )

        # Feed this round's agent content to Zep
        # Non-blocking — simulation continues even if this fails
        last_post_id, last_comment_id = await update_graph_from_round(
            project_id=project_id,
            db_path=str(db_path),
            round_num=round_num,
            last_post_id=last_post_id,
            last_comment_id=last_comment_id,
        )

    await env.close()

    # ------------------------------------------------------------------
    # Step 8: Extract SimulationResult from SQLite
    # ------------------------------------------------------------------
    result = _extract_results_from_db(
        db_path=db_path,
        simulation_id=simulation_id,
        profiles=profiles,
        personas=personas,
    )

    # ------------------------------------------------------------------
    # Step 8b: Apply SSR scoring to raw responses
    # ------------------------------------------------------------------
    try:
        result = _apply_ssr_scores(result)
        logger.info("Simulation %s: SSR scoring complete.", simulation_id)
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Simulation %s: SSR scoring failed — proceeding without scores. Error: %s",
            simulation_id,
            exc,
        )

    # ------------------------------------------------------------------
    # Step 9: Write high-level summary to Zep for ReportAgent context
    # ------------------------------------------------------------------
    await write_simulation_summary(
        project_id=project_id,
        simulation_id=simulation_id,
        community_breakdown=result.community_breakdown,
        key_themes=_extract_key_themes(result),
        rounds_completed=effective_rounds,
    )

    # ------------------------------------------------------------------
    # Step 10: Save result
    # ------------------------------------------------------------------
    result_path = project_dir / f"{simulation_id}_result.json"
    with open(result_path, "w", encoding="utf-8") as fh:
        json.dump(result.model_dump(), fh, indent=2)

    logger.info(
        "Simulation %s complete. Result saved to %s.", simulation_id, result_path
    )
    return result
