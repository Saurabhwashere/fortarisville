"""
direct_simulate.py — Per-segment direct simulation endpoint.

Streams SSE events as each respondent completes. No OASIS dependency —
uses llm_client.complete() directly with Helix persona prompts.

Route:
  POST /api/direct-simulate   (SSE streaming response)
"""

import logging

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from backend.services.direct_simulation_engine import run_simulation

logger = logging.getLogger(__name__)

router = APIRouter()


class DirectSimulateRequest(BaseModel):
    stimulus: str
    category: str
    questions: list[str] = []
    segment_ids: list[str]
    respondents_per_segment: int = 5
    segment_roles: dict[str, str] = {}   # segment_id -> "champion" | "swing" | "stress_test"


@router.post("")
async def direct_simulate(body: DirectSimulateRequest):
    """
    Run a per-segment simulation and stream results as SSE.

    Each SSE event is: data: {"event": "<type>", ...}\n\n

    Event types:
      segment_start        — segment simulation has begun
      response             — one respondent completed
      segment_complete     — all respondents for a segment done, with final_score
      simulation_complete  — all segments done, includes full report
      done                 — stream closed (data: {"done": true})
    """
    return StreamingResponse(
        run_simulation(
            stimulus=body.stimulus,
            category=body.category,
            questions=body.questions,
            segment_ids=body.segment_ids,
            respondents_per_segment=body.respondents_per_segment,
            segment_roles=body.segment_roles,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
