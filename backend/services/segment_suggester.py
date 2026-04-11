"""
segment_suggester.py — AI-powered Helix segment recommender.

Given a stimulus and category, recommends which Helix personas to include in
a synthetic consumer study and assigns champion / swing / stress_test roles.

Migrated from fortaris/backend/services/segment_suggester.py.
Adapted to use llm_client.complete() (OpenAI) instead of Anthropic directly.
"""

import json
import logging
import pathlib

from backend.services import llm_client

logger = logging.getLogger(__name__)

_DATA_PATH = pathlib.Path(__file__).parent.parent / "data" / "employee_personas.json"

# Display name overrides for the 26 key Helix segments used in the wizard
DISPLAY_NAMES: dict[str, dict] = {
    "101": {"name": "Affluent city professional",     "income": "$182k avg", "tags": ["sustainability-driven", "big spender", "culturally engaged"]},
    "102": {"name": "Wealthy inner-city resident",    "income": "$170k avg", "tags": ["progressive", "Melbourne/Sydney", "socially aware"]},
    "103": {"name": "Inner-city progressive",         "income": "$162k avg", "tags": ["environmentally conscious", "left-leaning", "experience seeker"]},
    "104": {"name": "Dual-income family",             "income": "$138k avg", "tags": ["young parents", "career peak", "big spender"]},
    "105": {"name": "Achievement-focused family",     "income": "$132k avg", "tags": ["family-first", "brand loyal", "tech adopter"]},
    "109": {"name": "Socially conscious high earner", "income": "$125k avg", "tags": ["values-driven", "Melbourne-based", "experience spender"]},
    "201": {"name": "Young urban achiever",           "income": "$124k avg", "tags": ["trend-first", "digital native", "fashion & food"]},
    "202": {"name": "Active healthy professional",    "income": "$117k avg", "tags": ["health-obsessed", "outdoor lifestyle", "Sydney"]},
    "203": {"name": "Cultural creative",              "income": "$118k avg", "tags": ["anti-mainstream", "Netflix", "climate conscious"]},
    "204": {"name": "City nightlife devotee",         "income": "$102k avg", "tags": ["fashion-forward", "nightlife", "left-leaning"]},
    "301": {"name": "Aspirational outer-suburban",    "income": "$125k avg", "tags": ["bargain hunter", "QLD/WA", "wealth builder"]},
    "302": {"name": "Aspiring immigrant family",      "income": "$111k avg", "tags": ["Melbourne", "achievement-focused", "open to advertising"]},
    "303": {"name": "Forward-focused family",         "income": "$109k avg", "tags": ["tech adopter", "QLD/WA/NT", "risk-taker"]},
    "304": {"name": "Established lifestyle seeker",   "income": "$100k avg", "tags": ["50+", "socially aware", "not status-driven"]},
    "401": {"name": "Home-proud DIY family",          "income": "$109k avg", "tags": ["house proud", "right-leaning", "self-employed"]},
    "402": {"name": "Working-class young family",     "income": "$97k avg",  "tags": ["mortgage pressure", "QLD", "large household"]},
    "404": {"name": "Conservative regional worker",   "income": "$88k avg",  "tags": ["traditional values", "regional", "Liberal voter"]},
    "407": {"name": "House-proud mainstream",         "income": "$82k avg",  "tags": ["deeply Australian", "conservative", "light internet"]},
    "501": {"name": "Struggling young parent",        "income": "$86k avg",  "tags": ["Brisbane", "cost-of-living anxious", "mobile-first"]},
    "502": {"name": "Tech-savvy young migrant",       "income": "$85k avg",  "tags": ["Indian heritage", "health-conscious", "religious"]},
    "503": {"name": "Fun First",                      "income": "$80k avg",  "tags": ["entertainment-focused", "social", "urban"]},
    "504": {"name": "Home entertainment fan",         "income": "$76k avg",  "tags": ["home tech focused", "city & country", "socially aware"]},
    "508": {"name": "Frugal retired homebody",        "income": "$44k avg",  "tags": ["65+", "avoids internet", "change-averse"]},
    "601": {"name": "Simple country life",            "income": "$70k avg",  "tags": ["rural NSW/VIC/QLD", "conservative", "light spender"]},
    "602": {"name": "Financially pressured parent",   "income": "$64k avg",  "tags": ["high unemployment area", "resentful", "commercial TV"]},
    "607": {"name": "Financially excluded",           "income": "$40k avg",  "tags": ["lowest income", "urban renter", "deeply resentful"]},
}


def _build_compact_list() -> str:
    lines = []
    for sid, info in DISPLAY_NAMES.items():
        tags = ", ".join(info["tags"])
        lines.append(f"- id={sid}: {info['name']} | {info['income']} | {tags}")
    return "\n".join(lines)


async def suggest_segments(
    stimulus: str,
    category: str,
    clarification: str | None = None,
) -> dict:
    """
    Recommend Helix segments for a synthetic consumer study.

    Returns either:
      {"type": "recommendation", "rationale": "...", "segments": [...]}
      {"type": "question", "question": "..."}

    Each segment item: {id, role_label, role_type, reason}
    role_type: "champion" | "swing" | "stress_test"
    """
    compact_list = _build_compact_list()

    system_prompt = f"""You are a consumer research strategist specialising in the Australian market.
Given a product, policy, or concept, recommend which consumer segments to
include in a synthetic research study.

Available segments:
{compact_list}

Rules:
1. Recommend 5–7 segments including at least: 2 champions, 1 swing, 1 stress test.
2. If the stimulus is too ambiguous to select confidently, return ONE clarifying question.
3. Return ONLY valid JSON. No explanation, no markdown.

Format A (recommendation):
{{"type":"recommendation","rationale":"...","segments":[{{"id":"...","role_label":"likely champion","role_type":"champion","reason":"..."}}]}}

Format B (clarifying question):
{{"type":"question","question":"..."}}"""

    user_content = f"Stimulus: {stimulus}\nCategory: {category}"
    if clarification:
        user_content += f"\nClarification: {clarification}"

    text = await llm_client.complete(
        system=system_prompt,
        user=user_content,
        json_mode=True,
    )

    result = json.loads(text)
    logger.info(
        "Segment suggestion complete: type=%s segments=%d",
        result.get("type"),
        len(result.get("segments", [])),
    )
    return result
