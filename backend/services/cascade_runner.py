"""
cascade_runner.py — Multi-phase opinion cascade simulation.

Runs multiple survey phases where each phase injects prior community sentiment
as background context, modelling information events (e.g. sustained negative media).

Each phase:
  1. Builds an enriched scenario_summary_override from prior phase results + event_description
  2. Runs survey_runner.run_survey() with that override
  3. Emits phase_start, phase_complete SSE events

Final event: cascade_complete with all phase results (time-series data).
"""

import asyncio
import json
import logging
import uuid
from typing import AsyncGenerator

from backend.models.simulation import SimulationConfig, SimulationStatus
from backend.services import survey_runner

logger = logging.getLogger(__name__)


def _sse(event: str, data: dict) -> str:
    return f"data: {json.dumps({'event': event, **data})}\n\n"


def _sse_done() -> str:
    return 'data: {"done": true}\n\n'


def _build_phase_context(
    base_scenario: str,
    prior_phases: list[dict],
    event_description: str,
) -> str:
    """
    Build an enriched scenario summary for a subsequent phase.

    Injects prior community scores as 'background consensus' and adds the
    new information event that triggers opinion shifts.
    """
    lines = [f"SCENARIO: {base_scenario}", ""]

    if prior_phases:
        lines.append("PRIOR COMMUNITY REACTIONS:")
        last_phase = prior_phases[-1]
        phase_scores = last_phase.get("community_scores", {})
        for community, scores in phase_scores.items():
            mean = scores.get("mean", 3.0)
            pct_pos = scores.get("pct_positive", 0)
            sentiment = "supportive" if mean >= 3.5 else "mixed" if mean >= 2.5 else "opposed"
            lines.append(f"  - {community}: {sentiment} (mean SSR {mean:.1f}/5, {pct_pos:.0f}% positive)")
        lines.append("")

    if event_description:
        lines.append(f"NEW DEVELOPMENT: {event_description}")
        lines.append("")
        lines.append(
            "Given this new information, respond with your updated view on the original scenario. "
            "Has this changed your position? If so, how and why?"
        )

    return "\n".join(lines)


async def run_cascade(
    base_scenario: str,
    phases: list[dict],  # [{label: str, event_description: str}, ...]
    project_id: str,
    respondents_per_phase: int = 3,
    population_size: int = 50,
) -> AsyncGenerator[str, None]:
    """
    Run a multi-phase opinion cascade and yield SSE events.

    Args:
        base_scenario:         The initial scenario / brief.
        phases:                List of phase definitions. Phase 1 uses base_scenario directly.
                               Phase 2+ inject prior results + event_description.
        project_id:            Project context (used for file paths).
        respondents_per_phase: Number of personas per phase (small for speed).
        population_size:       Population sample per phase.

    Yields:
        SSE-formatted strings.
    """
    if not phases:
        yield _sse("error", {"message": "At least one phase is required."})
        yield _sse_done()
        return

    all_phase_results: list[dict] = []
    prior_phases: list[dict] = []

    for phase_index, phase in enumerate(phases):
        phase_num = phase_index + 1
        phase_label = phase.get("label", f"Phase {phase_num}")
        event_description = phase.get("event_description", "")

        yield _sse("phase_start", {
            "phase_num": phase_num,
            "phase_label": phase_label,
            "total_phases": len(phases),
            "event_description": event_description,
        })

        # Build context for this phase
        if phase_num == 1:
            scenario_override = base_scenario
        else:
            scenario_override = _build_phase_context(
                base_scenario=base_scenario,
                prior_phases=prior_phases,
                event_description=event_description,
            )

        # Create a lightweight config
        config = SimulationConfig(
            population_size=population_size,
            rounds=1,
            seed_text=base_scenario,
            simulation_mode="survey",
            demo_mode=False,
        )

        simulation_id = f"cascade_{project_id}_{phase_num}_{uuid.uuid4().hex[:8]}"

        # Collect status updates for this phase
        phase_status_events: list[str] = []

        async def status_callback(status: SimulationStatus, pn: int = phase_num) -> None:
            evt = _sse("phase_progress", {
                "phase_num": pn,
                "round_current": status.round_current,
                "round_total": status.round_total,
                "community_sentiment": status.community_sentiment,
            })
            phase_status_events.append(evt)

        try:
            result = await survey_runner.run_survey(
                config=config,
                project_id=project_id,
                simulation_id=simulation_id,
                status_callback=status_callback,
                scenario_summary_override=scenario_override,
            )
        except Exception as exc:
            logger.error("cascade: phase %d failed: %s", phase_num, exc)
            yield _sse("error", {"message": f"Phase {phase_num} failed: {exc}"})
            yield _sse_done()
            return

        # Emit any status events collected
        for evt in phase_status_events:
            yield evt

        # Build phase result summary
        community_scores = result.community_scores or {}
        phase_result = {
            "phase_num": phase_num,
            "phase_label": phase_label,
            "event_description": event_description,
            "community_scores": {
                community: {
                    "mean": round(scores.get("mean", 3.0), 3),
                    "pct_positive": round(scores.get("pct_positive", 0), 1),
                    "pct_negative": round(scores.get("pct_negative", 0), 1),
                    "count": scores.get("count", 0),
                }
                for community, scores in (community_scores if isinstance(community_scores, dict) else {}).items()
            },
            "simulation_id": simulation_id,
        }

        all_phase_results.append(phase_result)
        prior_phases.append(phase_result)

        yield _sse("phase_complete", {
            "phase_num": phase_num,
            "phase_label": phase_label,
            "community_scores": phase_result["community_scores"],
        })

        logger.info("cascade: phase %d/%d complete", phase_num, len(phases))

    # Compute net shifts (last phase vs first phase)
    net_shifts = {}
    if len(all_phase_results) >= 2:
        first_scores = all_phase_results[0].get("community_scores", {})
        last_scores = all_phase_results[-1].get("community_scores", {})
        for community in first_scores:
            if community in last_scores:
                delta = round(
                    last_scores[community].get("mean", 3.0) - first_scores[community].get("mean", 3.0),
                    3,
                )
                net_shifts[community] = delta

    yield _sse("cascade_complete", {
        "phases": all_phase_results,
        "net_shifts": net_shifts,
        "total_phases": len(phases),
    })
    yield _sse_done()
