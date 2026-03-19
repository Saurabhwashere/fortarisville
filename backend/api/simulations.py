"""
simulations.py — FastAPI router for simulation lifecycle endpoints.

Routes:
  POST /api/simulations/run          — Start a simulation (returns immediately).
  GET  /api/simulations/{id}/status  — SSE stream of SimulationStatus updates.
  GET  /api/simulations/{id}/result  — Retrieve the completed SimulationResult.
"""

import asyncio
import json
import logging
import os
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse

from backend.models.simulation import (
    SimulationConfig,
    SimulationResult,
    SimulationRun,
    SimulationStatus,
)
from backend.services import oasis_simulation_runner
from backend.services import survey_runner

logger = logging.getLogger(__name__)

router = APIRouter()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _projects_dir() -> Path:
    env_val = os.environ.get("DATA_PROJECTS_DIR")
    if env_val:
        return Path(env_val)
    return Path(__file__).parent.parent / "data" / "projects"


def _status_path(project_id: str, simulation_id: str) -> Path:
    return _projects_dir() / project_id / f"{simulation_id}_status.json"


def _result_path(project_id: str, simulation_id: str) -> Path:
    return _projects_dir() / project_id / f"{simulation_id}_result.json"


def _run_path(project_id: str, simulation_id: str) -> Path:
    return _projects_dir() / project_id / f"{simulation_id}_run.json"


# ---------------------------------------------------------------------------
# POST /api/simulations/run
# ---------------------------------------------------------------------------


class _RunRequest(SimulationConfig.__class__):
    pass


from pydantic import BaseModel


class RunSimulationRequest(BaseModel):
    project_id: str
    config: SimulationConfig


class CompareRequest(BaseModel):
    project_id: str
    scenario_a: str
    scenario_b: str
    population_size: int = 100
    rounds: int = 3
    demo_mode: bool = False


class CommunityDivergence(BaseModel):
    community: str
    score_a: float
    score_b: float
    delta: float


class CompareResult(BaseModel):
    simulation_id_a: str
    simulation_id_b: str
    community_scores_a: dict
    community_scores_b: dict
    divergences: list[CommunityDivergence]


def _merge_full_results(
    simulation_id: str,
    survey_result: SimulationResult | BaseException,
    social_result: SimulationResult | BaseException,
) -> SimulationResult:
    """
    Merge survey and social simulation results into a single SimulationResult.

    Survey result provides the primary community_scores (SSR-calibrated).
    Social result provides the social rounds and raw social interactions.
    If either runner failed, falls back to the successful one.
    """
    survey_ok = isinstance(survey_result, SimulationResult)
    social_ok = isinstance(social_result, SimulationResult)

    if survey_ok and social_ok:
        # Combine raw_responses, tag each with its source mode
        tagged_survey = [
            {**r, "source": "survey"} for r in survey_result.raw_responses
        ]
        tagged_social = [
            {**r, "source": "social"} for r in social_result.raw_responses
        ]
        return SimulationResult(
            simulation_id=simulation_id,
            rounds=social_result.rounds,          # social rounds for narrative
            community_breakdown=social_result.community_breakdown,
            raw_responses=tagged_survey + tagged_social,
            community_scores=survey_result.community_scores,  # SSR scores as primary
            simulation_mode="full",
        )
    elif survey_ok:
        logger.warning(
            "Full simulation %s: social runner failed — returning survey result only.",
            simulation_id,
        )
        return survey_result.model_copy(update={
            "simulation_id": simulation_id,
            "simulation_mode": "full",
        })
    elif social_ok:
        logger.warning(
            "Full simulation %s: survey runner failed — returning social result only.",
            simulation_id,
        )
        return social_result.model_copy(update={
            "simulation_id": simulation_id,
            "simulation_mode": "full",
        })
    else:
        raise RuntimeError(
            f"Both runners failed. Survey: {survey_result}. Social: {social_result}"
        )


@router.post("/run", response_model=SimulationRun, status_code=202)
async def run_simulation(body: RunSimulationRequest):
    """
    Start a simulation for the given project.

    Launches the simulation as a background asyncio task and returns immediately
    with a SimulationRun object (status="running").
    """
    project_id = body.project_id
    config = body.config
    simulation_id = str(uuid4())

    # Ensure the project directory exists.
    project_dir = _projects_dir() / project_id
    project_dir.mkdir(parents=True, exist_ok=True)

    # Write initial SimulationRun record.
    run = SimulationRun(
        id=simulation_id,
        project_id=project_id,
        status="running",
        config=config,
    )
    run_file = _run_path(project_id, simulation_id)
    with open(run_file, "w", encoding="utf-8") as fh:
        json.dump(run.model_dump(mode="json"), fh, indent=2)

    # Write initial status JSON so the SSE endpoint never 404s immediately.
    initial_status = SimulationStatus(
        simulation_id=simulation_id,
        round_current=0,
        round_total=config.rounds,
        agents_complete=0,
        agents_total=config.population_size,
        status="running",
        message="Simulation initialising.",
    )
    status_file = _status_path(project_id, simulation_id)
    with open(status_file, "w", encoding="utf-8") as fh:
        json.dump(initial_status.model_dump(), fh, indent=2)

    # Define the status_callback used by the runner.
    async def status_callback(status: SimulationStatus) -> None:
        with open(status_file, "w", encoding="utf-8") as f:
            json.dump(status.model_dump(), f, indent=2)

    # Wrap runner call to handle failures gracefully.
    async def _run():
        try:
            mode = config.simulation_mode
            if mode == "survey":
                await survey_runner.run_survey(
                    config=config,
                    project_id=project_id,
                    simulation_id=simulation_id,
                    status_callback=status_callback,
                )
            elif mode == "social":
                await oasis_simulation_runner.run_simulation(
                    config=config,
                    project_id=project_id,
                    simulation_id=simulation_id,
                    status_callback=status_callback,
                )
            else:
                # "full" mode: run survey concurrently with social simulation
                survey_sim_id = f"{simulation_id}_survey"
                social_sim_id = f"{simulation_id}_social"

                async def survey_status_cb(status: SimulationStatus) -> None:
                    # Forward survey progress to the outer simulation's status file
                    await status_callback(
                        status.model_copy(update={"simulation_id": simulation_id})
                    )

                async def social_status_cb(status: SimulationStatus) -> None:
                    # Social updates tagged so frontend can distinguish
                    await status_callback(
                        status.model_copy(update={
                            "simulation_id": simulation_id,
                            "message": f"[social] {status.message or ''}",
                        })
                    )

                survey_result, social_result = await asyncio.gather(
                    survey_runner.run_survey(
                        config=config,
                        project_id=project_id,
                        simulation_id=survey_sim_id,
                        status_callback=survey_status_cb,
                    ),
                    oasis_simulation_runner.run_simulation(
                        config=config,
                        project_id=project_id,
                        simulation_id=social_sim_id,
                        status_callback=social_status_cb,
                    ),
                    return_exceptions=True,
                )

                # Merge the two results
                result = _merge_full_results(
                    simulation_id=simulation_id,
                    survey_result=survey_result,
                    social_result=social_result,
                )

                # Persist merged result
                project_dir = _projects_dir() / project_id
                import json as _json
                result_path = project_dir / f"{simulation_id}_result.json"
                with open(result_path, "w", encoding="utf-8") as fh:
                    _json.dump(result.model_dump(), fh, indent=2)

                return

        except Exception as exc:
            logger.exception("Simulation %s failed: %s", simulation_id, exc)
            failed_status = SimulationStatus(
                simulation_id=simulation_id,
                round_current=0,
                round_total=config.rounds,
                agents_complete=0,
                agents_total=config.population_size,
                status="failed",
                message=str(exc),
            )
            with open(status_file, "w", encoding="utf-8") as f:
                json.dump(failed_status.model_dump(), f, indent=2)

    asyncio.create_task(_run())
    return run


# ---------------------------------------------------------------------------
# GET /api/simulations/{simulation_id}/status
# ---------------------------------------------------------------------------


@router.get("/{simulation_id}/status")
async def get_simulation_status(
    simulation_id: str,
    project_id: str = Query(..., description="Project ID"),
):
    """
    Stream SimulationStatus updates as Server-Sent Events.

    Polls the status JSON file every 2 seconds until status is 'complete'
    or 'failed', then sends a final {"done": true} event.
    """
    status_file = _status_path(project_id, simulation_id)

    async def event_generator():
        terminal_statuses = {"complete", "failed"}
        while True:
            if status_file.exists():
                try:
                    with open(status_file, encoding="utf-8") as fh:
                        data = json.load(fh)
                    yield f"data: {json.dumps(data)}\n\n"
                    if data.get("status") in terminal_statuses:
                        yield 'data: {"done": true}\n\n'
                        return
                except (json.JSONDecodeError, OSError):
                    pass
            await asyncio.sleep(2)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


# ---------------------------------------------------------------------------
# GET /api/simulations/{simulation_id}/result
# ---------------------------------------------------------------------------


@router.get("/{simulation_id}/result", response_model=SimulationResult)
async def get_simulation_result(
    simulation_id: str,
    project_id: str = Query(..., description="Project ID"),
):
    """
    Return the completed SimulationResult, or 404 if not yet available.
    """
    result_file = _result_path(project_id, simulation_id)
    if not result_file.exists():
        raise HTTPException(status_code=404, detail="Simulation result not found.")
    try:
        with open(result_file, encoding="utf-8") as fh:
            data = json.load(fh)
        return SimulationResult(**data)
    except (json.JSONDecodeError, OSError, Exception) as exc:
        raise HTTPException(status_code=500, detail=f"Failed to read result: {exc}") from exc


# ---------------------------------------------------------------------------
# POST /api/simulations/compare
# ---------------------------------------------------------------------------


@router.post("/compare", response_model=CompareResult)
async def compare_scenarios(body: CompareRequest):
    """
    Run two scenario variants through the survey runner and return a
    side-by-side community score comparison.

    Uses survey mode (no OASIS) so both scenarios complete in ~2 min at
    100 agents × 3 rounds — suitable for a live demo.
    """
    project_id = body.project_id
    sim_id_a = str(uuid4())
    sim_id_b = str(uuid4())

    config_base = SimulationConfig(
        population_size=body.population_size,
        rounds=body.rounds,
        seed_text=body.scenario_a,
        simulation_mode="survey",
        demo_mode=body.demo_mode,
    )

    # Null status callback — compare doesn't need real-time updates
    async def _noop_status(_: SimulationStatus) -> None:
        pass

    try:
        result_a, result_b = await asyncio.gather(
            survey_runner.run_survey(
                config=config_base,
                project_id=project_id,
                simulation_id=sim_id_a,
                status_callback=_noop_status,
                scenario_summary_override=body.scenario_a,
            ),
            survey_runner.run_survey(
                config=config_base.model_copy(update={"seed_text": body.scenario_b}),
                project_id=project_id,
                simulation_id=sim_id_b,
                status_callback=_noop_status,
                scenario_summary_override=body.scenario_b,
            ),
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Comparison failed: {exc}") from exc

    scores_a: dict = result_a.community_scores or {}
    scores_b: dict = result_b.community_scores or {}

    # Compute divergences for communities present in both results
    all_communities = sorted(set(scores_a) | set(scores_b))
    divergences: list[CommunityDivergence] = []
    for community in all_communities:
        mean_a = scores_a.get(community, {}).get("mean", 3.0)
        mean_b = scores_b.get(community, {}).get("mean", 3.0)
        divergences.append(
            CommunityDivergence(
                community=community,
                score_a=round(mean_a, 3),
                score_b=round(mean_b, 3),
                delta=round(mean_b - mean_a, 3),
            )
        )

    # Sort by absolute delta descending (most divergent communities first)
    divergences.sort(key=lambda d: abs(d.delta), reverse=True)

    return CompareResult(
        simulation_id_a=sim_id_a,
        simulation_id_b=sim_id_b,
        community_scores_a=scores_a,
        community_scores_b=scores_b,
        divergences=divergences,
    )
