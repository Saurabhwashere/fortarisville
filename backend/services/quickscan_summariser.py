"""
quickscan_summariser.py — Generates directional bullets and focus group questions
from 15 synthetic consumer responses collected in a Quick Scan run.
"""

import json
import logging

from backend.services import llm_client

logger = logging.getLogger(__name__)


async def generate_quickscan(
    stimulus: str,
    responses: list[dict],  # each: {segment_id, segment_name, role_type, response_text, score}
    segments_used: list[dict],  # each: {id, name, role_type, reason}
) -> dict:
    """
    Single LLM call with all 15 responses in context.

    Returns:
        {
            bullets: [str x3],
            focus_group_questions: [str x5],
            supporters: [segment_name, ...],
            resistors: [segment_name, ...],
            segments_used: [...],
        }
    """
    # Build response block
    response_lines = []
    for r in responses:
        seg_name = r.get("segment_name", "Unknown")
        role = r.get("role_type", "swing")
        score = r.get("score", 50)
        text = r.get("response_text", "")
        response_lines.append(f"[{seg_name} / {role} / score:{score}]: {text}")

    responses_text = "\n".join(response_lines)

    system_prompt = (
        "You are a senior consumer research strategist specialising in the Australian market. "
        "You have just reviewed 15 synthetic consumer responses from representative Australian "
        "community segments (using the Roy Morgan Helix framework). "
        "Your task is to extract the directional signal and prepare the research team for follow-up."
    )

    user_prompt = f"""BRIEF / CONCEPT:
{stimulus}

SYNTHETIC CONSUMER RESPONSES (15 respondents across 5 Helix segments):
{responses_text}

---

Based on these 15 responses, provide:

1. Three directional bullets — what is the clear early signal? Be specific and actionable.
2. Which segments are likely supporters vs resistors based on scores and language.
3. Five sharp focus group questions to validate these hypotheses with real consumers.

Return ONLY valid JSON in this exact format:
{{
  "bullets": ["bullet 1", "bullet 2", "bullet 3"],
  "supporters": ["segment name", ...],
  "resistors": ["segment name", ...],
  "focus_group_questions": ["question 1", "question 2", "question 3", "question 4", "question 5"]
}}"""

    text = await llm_client.complete(
        system=system_prompt,
        user=user_prompt,
        json_mode=True,
    )

    result = json.loads(text)
    result["segments_used"] = segments_used

    logger.info(
        "quickscan_summariser: complete — bullets=%d questions=%d",
        len(result.get("bullets", [])),
        len(result.get("focus_group_questions", [])),
    )
    return result
