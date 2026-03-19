"""
reports.py — FastAPI router for /api/reports endpoints.

Routes:
  POST /api/reports/generate          — Stream a report as SSE
  GET  /api/reports/{simulation_id}   — Check if a result exists / return metadata
"""

import json
import logging
import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse

from backend.models.simulation import ReportRequest, ReportChunk
from backend.services import report_agent

logger = logging.getLogger(__name__)

router = APIRouter()


def _projects_dir() -> Path:
    env_val = os.environ.get("DATA_PROJECTS_DIR")
    if env_val:
        return Path(env_val)
    return Path(__file__).parent.parent / "data" / "projects"


# ---------------------------------------------------------------------------
# POST /api/reports/generate
# ---------------------------------------------------------------------------


@router.post("/generate")
async def generate_report(payload: ReportRequest):
    """
    Stream a research report for a completed simulation as Server-Sent Events.

    Each event carries: data: {"chunk": "...", "done": false}
    The final event carries: data: {"chunk": "", "done": true}
    """
    simulation_id = payload.simulation_id
    project_id = payload.project_id

    # Verify the result file exists before starting the stream.
    result_path = _projects_dir() / project_id / f"{simulation_id}_result.json"
    if not result_path.exists():
        raise HTTPException(
            status_code=404,
            detail=f"Simulation result not found for simulation_id={simulation_id}, project_id={project_id}",
        )

    async def event_generator():
        try:
            async for chunk in report_agent.generate_report(
                simulation_id=simulation_id,
                project_id=project_id,
            ):
                # Escape the chunk for safe JSON embedding
                event_data = json.dumps({"chunk": chunk, "done": False})
                yield f"data: {event_data}\n\n"
        except FileNotFoundError as exc:
            error_data = json.dumps({"chunk": "", "done": True, "error": str(exc)})
            yield f"data: {error_data}\n\n"
            return
        except Exception as exc:
            logger.exception(
                "Report generation failed for simulation %s: %s", simulation_id, exc
            )
            error_data = json.dumps({"chunk": "", "done": True, "error": str(exc)})
            yield f"data: {error_data}\n\n"
            return

        # Send the terminal done event
        yield f'data: {{"chunk": "", "done": true}}\n\n'

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


# ---------------------------------------------------------------------------
# GET /api/reports/{simulation_id}
# ---------------------------------------------------------------------------


@router.get("/{simulation_id}")
async def get_report(
    simulation_id: str,
    project_id: str = Query(..., description="Project ID"),
):
    """
    Check whether a simulation result exists and return basic report metadata.

    Returns 404 if the result file is not found.
    """
    project_dir = _projects_dir() / project_id
    result_path = project_dir / f"{simulation_id}_result.json"

    if not result_path.exists():
        raise HTTPException(
            status_code=404,
            detail=f"No result found for simulation_id={simulation_id}, project_id={project_id}",
        )

    # Load minimal metadata from the result file
    try:
        with open(result_path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (json.JSONDecodeError, OSError) as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to read simulation result: {exc}",
        ) from exc

    rounds = data.get("rounds", [])
    community_breakdown = data.get("community_breakdown", {})

    return {
        "simulation_id": simulation_id,
        "project_id": project_id,
        "rounds_completed": len(rounds),
        "community_breakdown": community_breakdown,
        "result_available": True,
    }
