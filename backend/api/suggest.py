"""
suggest.py — Segment suggestion endpoint.

Route:
  POST /api/suggest-segments
"""

import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.services.segment_suggester import suggest_segments

logger = logging.getLogger(__name__)

router = APIRouter()


class SuggestRequest(BaseModel):
    stimulus: str
    category: str
    clarification: str | None = None


@router.post("")
async def suggest(body: SuggestRequest):
    """
    Suggest Helix segments for a synthetic consumer study.

    Returns:
      {"type": "recommendation", "rationale": "...", "segments": [...]}
      or
      {"type": "question", "question": "..."}
    """
    try:
        return await suggest_segments(
            stimulus=body.stimulus,
            category=body.category,
            clarification=body.clarification,
        )
    except Exception as exc:
        logger.exception("Segment suggestion failed: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc)) from exc
