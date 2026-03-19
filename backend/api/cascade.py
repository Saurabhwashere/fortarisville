"""
cascade.py — Opinion Cascade endpoint.

POST /api/cascade  (SSE streaming)

Runs a multi-phase simulation where information events are injected between
phases, modelling the effect of sustained media coverage or campaign events.
"""

import logging

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from backend.services.cascade_runner import run_cascade

logger = logging.getLogger(__name__)
router = APIRouter()


class CascadePhase(BaseModel):
    label: str
    event_description: str = ""


class CascadeRequest(BaseModel):
    base_scenario: str
    phases: list[CascadePhase]
    project_id: str = "cascade_default"
    respondents_per_phase: int = 3
    population_size: int = 50


@router.post("")
async def cascade(body: CascadeRequest):
    """
    Run a multi-phase opinion cascade simulation.

    Returns SSE stream with phase_start, phase_progress, phase_complete,
    cascade_complete, and done events.
    """
    phases_dicts = [{"label": p.label, "event_description": p.event_description} for p in body.phases]

    return StreamingResponse(
        run_cascade(
            base_scenario=body.base_scenario,
            phases=phases_dicts,
            project_id=body.project_id,
            respondents_per_phase=body.respondents_per_phase,
            population_size=body.population_size,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
