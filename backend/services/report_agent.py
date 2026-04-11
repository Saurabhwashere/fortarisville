"""
report_agent.py — Generates a structured research report from a completed simulation.

Loads SimulationResult and GraphResult from disk, builds a detailed prompt,
and streams the LLM response token by token.
"""

import json
import logging
import os
from collections import defaultdict
from pathlib import Path
from typing import AsyncGenerator

from backend.services import llm_client

logger = logging.getLogger(__name__)

EMPLOYEE_COMMUNITIES = [
    "Individual Contributor",
    "Senior Lead IC",
    "Manager",
    "Senior Manager Director",
    "Executive",
]


def _projects_dir() -> Path:
    env_val = os.environ.get("DATA_PROJECTS_DIR")
    if env_val:
        return Path(env_val)
    return Path(__file__).parent.parent / "data" / "projects"


def _extract_community_themes(
    simulation_result: dict,
    graph_result: dict,
) -> dict[str, list[str]]:
    """
    Extract response themes per Helix community from the simulation result.

    Scans the last round of raw_responses for each community and collects
    up to 5 response excerpts as representative themes.
    """
    raw_responses = simulation_result.get("raw_responses", [])
    rounds_data = simulation_result.get("rounds", [])

    # Determine the last round number
    last_round = max((r.get("round", 0) for r in raw_responses), default=0)

    community_themes: dict[str, list[str]] = defaultdict(list)
    for entry in raw_responses:
        if entry.get("round") != last_round:
            continue
        community = entry.get("community", "Unknown")
        response = entry.get("response", "").strip()
        if response and response != "[no response]":
            community_themes[community].append(response)

    # Keep at most 5 excerpts per community (truncated to ~200 chars each)
    trimmed: dict[str, list[str]] = {}
    for community in EMPLOYEE_COMMUNITIES:
        excerpts = community_themes.get(community, [])[:5]
        trimmed[community] = [e[:200] for e in excerpts]

    return trimmed


def _find_notable_divergences(community_themes: dict[str, list[str]]) -> str:
    """
    Build a brief narrative of which communities diverged most in their responses.
    Returns a plain-text summary for inclusion in the prompt.
    """
    populated = [c for c in EMPLOYEE_COMMUNITIES if community_themes.get(c)]
    if len(populated) < 2:
        return "Insufficient community data to identify divergences."

    lines = []
    for community in populated:
        excerpts = community_themes[community]
        if excerpts:
            lines.append(f"- {community}: {excerpts[0][:150]}")

    return "\n".join(lines) if lines else "No notable divergences detected."


def _build_confidence_section(
    community_scores: dict,
    community_breakdown: dict,
    n_rounds: int,
    rounds_data: list[dict],
) -> str:
    """
    Build a data-driven confidence section from SSR scores.

    Replaces the LLM-written vague "Confidence Assessment" with calculated metrics:
    - Standard error per community (from population size)
    - Round-to-round stability score (variance as a consensus signal)
    - SSR score distribution per community
    """
    import math

    if not community_scores:
        return "No quantitative scores available for this simulation (social-only mode)."

    lines = ["**Score Summary (1–5 scale)**\n"]
    lines.append("| Community | Mean Score | Std Dev | % Positive | % Negative | n | Std Error |")
    lines.append("|-----------|-----------|---------|------------|------------|---|-----------|")

    for community in EMPLOYEE_COMMUNITIES:
        cs = community_scores.get(community)
        if not cs:
            continue
        mean = cs.get("mean", 3.0)
        std_dev = cs.get("std_dev", 0.0)
        pct_pos = cs.get("pct_positive", 0.0)
        pct_neg = cs.get("pct_negative", 0.0)
        n = cs.get("count", 1)
        std_error = round(std_dev / math.sqrt(n), 3) if n > 0 else 0.0
        lines.append(
            f"| {community} | {mean:.2f} | {std_dev:.2f} | {pct_pos:.0f}% | {pct_neg:.0f}% | {n} | ±{std_error:.2f} |"
        )

    # Round-to-round stability: compare community scores across rounds
    if n_rounds >= 2 and rounds_data:
        round_means: dict[str, list[float]] = {}
        for rd in rounds_data:
            rd_scores = rd.get("community_scores") or {}
            for community, cs_data in rd_scores.items():
                if isinstance(cs_data, dict):
                    round_means.setdefault(community, []).append(cs_data.get("mean", 3.0))

        stability_lines = []
        for community, means in round_means.items():
            if len(means) >= 2:
                import statistics
                variance = statistics.variance(means) if len(means) > 1 else 0.0
                stability = "High" if variance < 0.1 else "Moderate" if variance < 0.3 else "Low"
                stability_lines.append(f"  - {community}: {stability} (round variance: {variance:.3f})")

        if stability_lines:
            lines.append("\n**Round-to-Round Stability**")
            lines.extend(stability_lines)
            lines.append("\nHigh stability = strong consensus. Low stability = emerging or contested opinion.")

    pass  # no footnote needed
    return "\n".join(lines)


async def generate_report(
    simulation_id: str,
    project_id: str,
) -> AsyncGenerator[str, None]:
    """
    Load simulation + graph results, build prompts, and stream a research report.

    Args:
        simulation_id: The simulation run ID.
        project_id: The owning project ID.

    Yields:
        Token chunks from the LLM as they arrive.

    Raises:
        FileNotFoundError: If required data files are missing.
        llm_client.LLMError: On LLM API failures.
    """
    project_dir = _projects_dir() / project_id

    # ------------------------------------------------------------------
    # Load SimulationResult
    # ------------------------------------------------------------------
    result_path = project_dir / f"{simulation_id}_result.json"
    if not result_path.exists():
        raise FileNotFoundError(
            f"Simulation result not found: {result_path}"
        )
    with open(result_path, encoding="utf-8") as fh:
        simulation_result = json.load(fh)

    # ------------------------------------------------------------------
    # Load GraphResult
    # ------------------------------------------------------------------
    graph_path = project_dir / "graph.json"
    if not graph_path.exists():
        raise FileNotFoundError(f"Graph result not found: {graph_path}")
    with open(graph_path, encoding="utf-8") as fh:
        graph_result = json.load(fh)

    # ------------------------------------------------------------------
    # Extract key data
    # ------------------------------------------------------------------
    scenario_summary: str = graph_result.get("scenario_summary", "No scenario summary available.")
    simulation_axes: list[str] = graph_result.get("simulation_axes", [])
    community_breakdown: dict = simulation_result.get("community_breakdown", {})
    rounds_data: list[dict] = simulation_result.get("rounds", [])
    community_scores: dict = simulation_result.get("community_scores") or {}
    simulation_mode: str = simulation_result.get("simulation_mode", "social")

    n_agents: int = 0
    n_rounds: int = len(rounds_data)
    if rounds_data:
        n_agents = rounds_data[0].get("agent_count", 0)

    community_themes = _extract_community_themes(simulation_result, graph_result)
    divergences_text = _find_notable_divergences(community_themes)

    # Build quantitative confidence section from SSR scores (replaces vague LLM assessment)
    confidence_text = _build_confidence_section(
        community_scores=community_scores,
        community_breakdown=community_breakdown,
        n_rounds=n_rounds,
        rounds_data=rounds_data,
    )

    # ------------------------------------------------------------------
    # Build system prompt
    # ------------------------------------------------------------------
    system_prompt = (
        f"You are a senior organisational psychologist and change management specialist. "
        f"You are helping a leadership team anticipate how their employees will react to "
        f"a major decision or policy change. You have been given the results of a simulation where "
        f"{n_agents} synthetic employees — sampled across role levels and psychological profiles — "
        f"responded to the following scenario across {n_rounds} rounds of interaction. "
        f"Write a structured decision readout."
    )

    # ------------------------------------------------------------------
    # Build user prompt
    # ------------------------------------------------------------------
    axes_text = "\n".join(f"  - {axis}" for axis in simulation_axes) if simulation_axes else "  - Not specified"

    # Community breakdown stats
    breakdown_lines = []
    for community in EMPLOYEE_COMMUNITIES:
        data = community_breakdown.get(community, {})
        pct = data.get("population_pct", data.get("pct", 0))
        count = data.get("count", 0)
        breakdown_lines.append(f"  - {community}: {count} agents ({pct:.1f}%)")
    breakdown_text = "\n".join(breakdown_lines)

    # Community response themes
    themes_lines = []
    for community in EMPLOYEE_COMMUNITIES:
        excerpts = community_themes.get(community, [])
        if excerpts:
            themes_lines.append(f"\n  {community}:")
            for excerpt in excerpts:
                themes_lines.append(f"    * {excerpt}")
        else:
            themes_lines.append(f"\n  {community}: No responses recorded.")
    themes_text = "\n".join(themes_lines)

    # Final round world state
    final_world_state = ""
    if rounds_data:
        last_round = rounds_data[-1]
        final_world_state = last_round.get("world_state", "")

    user_prompt = f"""SCENARIO SUMMARY:
{scenario_summary}

SIMULATION AXES (dimensions tracked across rounds):
{axes_text}

POPULATION COMMUNITY BREAKDOWN:
{breakdown_text}

COMMUNITY RESPONSE THEMES (from final round):
{themes_text}

NOTABLE DIVERGENCES BETWEEN COMMUNITIES:
{divergences_text}

FINAL ROUND WORLD STATE (analyst summary):
{final_world_state}

QUANTITATIVE CONFIDENCE DATA (pre-calculated — include verbatim in the Confidence Assessment section):
{confidence_text}

---

Please write the full structured decision readout. Include ALL of the following sections in order, using the exact headings shown:

## Decision Readout
## What We Tested
## How Each Group Responds
(Include one subsection per role group: Individual Contributor, Senior Lead IC, Manager, Senior Manager Director, Executive)
## What They Care About
## Where You'll Face Pushback
## How Confident Should You Be
(Include the quantitative score table and stability data provided above. Add brief interpretation — do not replace the data with qualitative prose.)
## What to Do Before You Announce

Write in clear, direct language suitable for a leadership audience. Be specific about differences between role groups. Cite population percentages where relevant. The report should be actionable and suitable for a senior leadership team making a major decision."""

    # ------------------------------------------------------------------
    # Stream LLM response
    # ------------------------------------------------------------------
    report_model = os.environ.get("REPORT_MODEL", "gpt-4o")
    logger.info(
        "Generating report for simulation %s / project %s using model %s",
        simulation_id,
        project_id,
        report_model,
    )

    async for chunk in llm_client.stream(
        system=system_prompt,
        user=user_prompt,
        model=report_model,
    ):
        yield chunk
