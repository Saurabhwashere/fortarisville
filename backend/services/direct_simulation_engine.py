"""
direct_simulation_engine.py — Fast per-segment simulation engine.

Runs N respondents per selected Helix segment concurrently, streams SSE events
in real time, and produces a structured report without OASIS.

Migrated from fortaris/backend/services/simulation_engine.py.
Adapted to use llm_client.complete() (OpenAI) instead of Anthropic directly.
All scoring, prompt-building, and queue-based streaming logic is preserved.
"""

import asyncio
import json
import logging
import pathlib
import re

from backend.services import llm_client
from backend.services.segment_suggester import DISPLAY_NAMES
from backend.services.report_generator import generate_report

logger = logging.getLogger(__name__)

_DATA_PATH = pathlib.Path(__file__).parent.parent / "data" / "employee_personas.json"


# ---------------------------------------------------------------------------
# SSE helpers
# ---------------------------------------------------------------------------


def _sse(event: str, data: dict) -> str:
    """Format as SSE with type embedded in the data payload (no named events)."""
    return f"data: {json.dumps({'event': event, **data})}\n\n"


def _sse_done() -> str:
    return 'data: {"done": true}\n\n'


# ---------------------------------------------------------------------------
# Persona loading
# ---------------------------------------------------------------------------


def load_personas(segment_ids: list[str], segment_roles: dict[str, str]) -> dict:
    """
    Load Helix persona dicts for the given segment IDs from employee_personas.json.

    Returns {segment_id: persona_dict} with display_name and role_type injected.
    """
    with open(_DATA_PATH, encoding="utf-8") as fh:
        raw = json.load(fh)

    flat: dict[str, dict] = {}
    for community in raw["communities"]:
        for p in community.get("personas", []):
            flat[p["id"]] = p

    result: dict[str, dict] = {}
    for sid in segment_ids:
        if sid not in flat:
            logger.warning("Persona id=%s not found in employee_personas.json — skipping.", sid)
            continue
        p = flat[sid].copy()
        display_info = DISPLAY_NAMES.get(sid, {})
        p["display_name"] = display_info.get("name", p.get("name", sid))
        p["role_type"] = segment_roles.get(sid, "swing")
        result[sid] = p
    return result


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------


def score_response(text: str, role_type: str) -> int:
    """
    Score a response text on a 0–100% intent scale.

    Combines a role-based base score with keyword bonuses and penalties.
    Returns an integer in [10, 95].
    """
    t = text.lower()
    base = {"champion": 76, "swing": 54, "stress_test": 32}.get(role_type, 54)

    pos_words = [
        "definitely", "love", "exactly", "finally", "welcome", "value",
        "would use", "would take", "absolutely", "excellent", "great",
        "appreciate", "makes sense", "strongly",
    ]
    neg_words = [
        "but", "however", "concern", "worry", "fine print", "not sure",
        "depends", "need to know", "unclear", "conditional", "only if", "question",
    ]
    strong_neg_words = [
        "never", "absolutely not", "unfair", "opposed", "against",
        "no interest", "not for me", "wouldn't", "would not",
    ]

    pos = sum(3 for w in pos_words if w in t)
    neg = sum(4 for w in neg_words if w in t)
    strong = sum(9 for w in strong_neg_words if w in t)

    return max(10, min(95, base + pos - neg - strong))


def score_to_label(score: int) -> str:
    if score >= 80:
        return f"{score}% — strongly positive"
    if score >= 65:
        return f"{score}% — positive"
    if score >= 50:
        return f"{score}% — cautiously positive"
    if score >= 35:
        return f"{score}% — mixed / conditional"
    return f"{score}% — resistant"


# ---------------------------------------------------------------------------
# Prompt building
# ---------------------------------------------------------------------------

_VARIETY_SUFFIXES = [
    "",
    " Be direct.",
    " Be specific to your circumstances.",
    " Focus on your main concern.",
    " Think about the practical implications.",
]


def build_prompt(
    persona: dict,
    stimulus: str,
    category: str,
    questions: list[str],
    index: int,
) -> str:
    backstory = persona.get("llm_persona_prompt", "")
    thoughts = " · ".join(
        f'"{t}"' for t in (persona.get("thought_cloud") or [])[:6]
    )
    qs = "\n".join(f"- {q}" for q in questions) if questions else "- What is your overall reaction?"
    variety = _VARIETY_SUFFIXES[index % len(_VARIETY_SUFFIXES)]

    return (
        f"{backstory}\n\n"
        f"Key beliefs: {thoughts}\n\n"
        f"---\n"
        f"STIMULUS: {stimulus}\n"
        f"CATEGORY: {category}\n"
        f"QUESTIONS:\n{qs}\n\n"
        f"Respond authentically as this person. Draw on your values and financial situation.\n"
        f"2-4 sentences maximum. End with a clear statement of your overall reaction.{variety}"
    )


# ---------------------------------------------------------------------------
# Segment simulation
# ---------------------------------------------------------------------------


async def simulate_one_segment(
    seg_id: str,
    persona: dict,
    stimulus: str,
    category: str,
    questions: list[str],
    respondents_per_segment: int,
    queue: asyncio.Queue,
) -> tuple[str, int, str]:
    """Run all respondents for one segment, pushing SSE events into the queue."""
    role_type = persona.get("role_type", "swing")
    scores: list[int] = []
    last_response = ""

    await queue.put(_sse("segment_start", {
        "segment_id": seg_id,
        "segment_name": persona["display_name"],
    }))

    for i in range(respondents_per_segment):
        prompt = build_prompt(persona, stimulus, category, questions, i)
        try:
            response_text = await llm_client.complete(
                system=(
                    "You are simulating an Australian consumer. "
                    "Respond authentically as this person. "
                    "Never break character. Never mention AI."
                ),
                user=prompt,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("direct_sim: LLM call failed for seg=%s resp=%d: %s", seg_id, i, exc)
            response_text = "I'm not sure how to respond to that."

        score = score_response(response_text, role_type)
        scores.append(score)
        last_response = response_text

        await queue.put(_sse("response", {
            "segment_id": seg_id,
            "segment_name": persona["display_name"],
            "respondent_index": i + 1,
            "total_respondents": respondents_per_segment,
            "response_text": response_text,
            "score": score,
            "score_label": score_to_label(score),
        }))

    final_score = round(sum(scores) / len(scores))

    await queue.put(_sse("segment_complete", {
        "segment_id": seg_id,
        "final_score": final_score,
        "population_k": persona.get("population_k", 0),
        "display_name": persona["display_name"],
        "role_type": role_type,
    }))

    return seg_id, final_score, last_response


# ---------------------------------------------------------------------------
# Main SSE generator
# ---------------------------------------------------------------------------


async def run_simulation(
    stimulus: str,
    category: str,
    questions: list[str],
    segment_ids: list[str],
    respondents_per_segment: int,
    segment_roles: dict[str, str],
):
    """
    Async generator that yields SSE strings for a direct per-segment simulation.

    All segments run concurrently; events are streamed to the caller as they
    arrive via an asyncio.Queue.
    """
    personas = load_personas(segment_ids, segment_roles)
    valid_ids = [sid for sid in segment_ids if sid in personas]
    num_segments = len(valid_ids)

    if num_segments == 0:
        yield _sse("error", {"message": "No valid segment IDs provided."})
        yield _sse_done()
        return

    logger.info(
        "direct_sim: start — segments=%d respondents_each=%d total_llm_calls=%d",
        num_segments,
        respondents_per_segment,
        num_segments * respondents_per_segment,
    )

    queue: asyncio.Queue = asyncio.Queue()

    async def run_and_signal(seg_id: str, persona: dict) -> None:
        result = await simulate_one_segment(
            seg_id=seg_id,
            persona=persona,
            stimulus=stimulus,
            category=category,
            questions=questions,
            respondents_per_segment=respondents_per_segment,
            queue=queue,
        )
        await queue.put(("__done__", result))

    tasks = [
        asyncio.create_task(run_and_signal(sid, personas[sid]))
        for sid in valid_ids
    ]

    segment_data: dict[str, dict] = {}
    done_count = 0

    while done_count < num_segments:
        item = await queue.get()
        if isinstance(item, tuple) and item[0] == "__done__":
            _, (seg_id, final_score, last_response) = item
            segment_data[seg_id] = {
                "final_score": final_score,
                "population_k": personas[seg_id].get("population_k", 0),
                "display_name": personas[seg_id]["display_name"],
                "role_type": personas[seg_id].get("role_type", "swing"),
                "last_response": last_response,
            }
            done_count += 1
        else:
            yield item

    # Ensure all tasks completed cleanly
    await asyncio.gather(*tasks, return_exceptions=True)

    # Build structured report
    report = generate_report(
        stimulus=stimulus,
        category=category,
        segment_data=segment_data,
    )

    logger.info("direct_sim: complete — aggregate_score=%d", report["aggregate_score"])

    yield _sse("simulation_complete", {
        "aggregate_score": report["aggregate_score"],
        "population_total_k": report["population_total_k"],
        "report": report,
    })
    yield _sse_done()
