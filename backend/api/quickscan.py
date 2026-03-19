"""
quickscan.py — Quick Scan endpoint: single-field brief → 60s directional insights.

POST /api/quickscan  (SSE streaming)

Flow:
  1. Auto-call segment_suggester.suggest_segments() → top 5 segments
  2. Run direct_simulation_engine with respondents_per_segment=3
  3. On completion: call quickscan_summariser.generate_quickscan()
  4. Stream all events including final quickscan_result

Event types:
  status          — progress messages (selecting_segments, simulating, generating)
  segment_start   — mirrored from direct_simulation_engine
  response        — mirrored from direct_simulation_engine
  segment_complete — mirrored from direct_simulation_engine
  quickscan_result — final output: {bullets, focus_group_questions, supporters, resistors, segments_used}
  done            — stream closed
"""

import json
import logging

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from backend.services import segment_suggester, quickscan_summariser
from backend.services.direct_simulation_engine import (
    load_personas,
    simulate_one_segment,
)
import asyncio

logger = logging.getLogger(__name__)
router = APIRouter()


class QuickScanRequest(BaseModel):
    brief: str
    category: str = "General"


def _sse(event: str, data: dict) -> str:
    return f"data: {json.dumps({'event': event, **data})}\n\n"


def _sse_done() -> str:
    return 'data: {"done": true}\n\n'


async def _run_quickscan(brief: str, category: str):
    """Async generator yielding SSE events for a Quick Scan run."""

    # Step 1: Select segments
    yield _sse("status", {"phase": "selecting_segments", "message": "Selecting best segments for this brief…"})

    try:
        suggestion = await segment_suggester.suggest_segments(
            stimulus=brief,
            category=category,
        )
    except Exception as exc:
        logger.error("quickscan: segment_suggester failed: %s", exc)
        yield _sse("error", {"message": "Segment selection failed. Please try again."})
        yield _sse_done()
        return

    # If clarification needed, fall back to top 5 default segments
    if suggestion.get("type") == "question":
        segments = [
            {"id": "104", "role_label": "likely champion", "role_type": "champion", "reason": "Default"},
            {"id": "301", "role_label": "swing", "role_type": "swing", "reason": "Default"},
            {"id": "402", "role_label": "swing", "role_type": "swing", "reason": "Default"},
            {"id": "602", "role_label": "stress test", "role_type": "stress_test", "reason": "Default"},
            {"id": "103", "role_label": "likely champion", "role_type": "champion", "reason": "Default"},
        ]
    else:
        segments = suggestion.get("segments", [])[:5]

    if not segments:
        yield _sse("error", {"message": "No segments selected."})
        yield _sse_done()
        return

    segment_ids = [s["id"] for s in segments]
    segment_roles = {s["id"]: s.get("role_type", "swing") for s in segments}

    yield _sse("segments_selected", {
        "segments": [{"id": s["id"], "role_type": s.get("role_type", "swing"), "reason": s.get("reason", "")} for s in segments],
    })

    # Step 2: Simulate 3 respondents per segment
    yield _sse("status", {"phase": "simulating", "message": "Simulating 15 respondents across 5 segments…"})

    personas = load_personas(segment_ids, segment_roles)
    valid_ids = [sid for sid in segment_ids if sid in personas]

    if not valid_ids:
        yield _sse("error", {"message": "No valid personas found for selected segments."})
        yield _sse_done()
        return

    queue: asyncio.Queue = asyncio.Queue()
    all_responses: list[dict] = []

    async def run_and_signal(seg_id: str, persona: dict) -> None:
        result = await simulate_one_segment(
            seg_id=seg_id,
            persona=persona,
            stimulus=brief,
            category=category,
            questions=[],
            respondents_per_segment=3,
            queue=queue,
        )
        await queue.put(("__done__", result))

    tasks = [
        asyncio.create_task(run_and_signal(sid, personas[sid]))
        for sid in valid_ids
    ]

    segment_summaries: dict[str, dict] = {}
    done_count = 0

    while done_count < len(valid_ids):
        item = await queue.get()
        if isinstance(item, tuple) and item[0] == "__done__":
            _, (seg_id, final_score, last_response) = item
            segment_summaries[seg_id] = {
                "final_score": final_score,
                "display_name": personas[seg_id].get("display_name", seg_id),
                "role_type": personas[seg_id].get("role_type", "swing"),
                "last_response": last_response,
            }
            done_count += 1
        else:
            # Mirror SSE events from simulation
            yield item
            # Collect response events for summariser
            try:
                parsed = json.loads(item.replace("data: ", "").strip())
                if parsed.get("event") == "response":
                    all_responses.append({
                        "segment_id": parsed.get("segment_id"),
                        "segment_name": parsed.get("segment_name"),
                        "role_type": segment_roles.get(parsed.get("segment_id", ""), "swing"),
                        "response_text": parsed.get("response_text", ""),
                        "score": parsed.get("score", 50),
                    })
            except Exception:
                pass

    await asyncio.gather(*tasks, return_exceptions=True)

    # Step 3: Generate quick scan summary
    yield _sse("status", {"phase": "generating", "message": "Generating directional insights…"})

    segments_used = [
        {
            "id": s["id"],
            "name": personas.get(s["id"], {}).get("display_name", s["id"]),
            "role_type": s.get("role_type", "swing"),
        }
        for s in segments if s["id"] in personas
    ]

    try:
        quickscan_result = await quickscan_summariser.generate_quickscan(
            stimulus=brief,
            responses=all_responses,
            segments_used=segments_used,
        )
    except Exception as exc:
        logger.error("quickscan: summariser failed: %s", exc)
        yield _sse("error", {"message": "Summary generation failed. Please try again."})
        yield _sse_done()
        return

    yield _sse("quickscan_result", quickscan_result)
    yield _sse_done()


@router.post("")
async def quickscan(body: QuickScanRequest):
    """
    Run a Quick Scan: auto-select segments, simulate 15 respondents, generate insights.
    Returns SSE stream.
    """
    return StreamingResponse(
        _run_quickscan(brief=body.brief, category=body.category),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
