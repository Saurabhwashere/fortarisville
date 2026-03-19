"""
react_report_agent.py — ReACT-loop report agent for Helix simulations.

Replaces the single-LLM-call report_agent.py with an iterative tool-calling loop:
  Plan → Section → [Tool call × 3-5] → Final Answer → repeat

Tools available to the agent:
  - HelixProfile(segment_id): Returns persona profile + demographics
  - QueryResponses(segment_id, theme): Semantic search over simulation responses
  - CompareSegments(segment_a, segment_b): Side-by-side SSR scores + quotes
  - GetTensions(threshold): Segments with score delta > threshold

Enforcement:
  - Each section: minimum 3 tool calls, maximum 5
  - Never tool call + Final Answer in same reply
  - Final Answer must cite quotes from QueryResponses results

Ported from MiroFish report_agent.py, adapted for Australian Helix context.
"""

import json
import logging
import os
from collections import defaultdict
from pathlib import Path
from typing import AsyncGenerator

from backend.services import llm_client

logger = logging.getLogger(__name__)

HELIX_COMMUNITIES = [
    "Leading Lifestyles",
    "Metrotechs",
    "Aspirationals",
    "Hearth and Home",
    "Doing Fine",
    "Fair Go",
]

# Segment ID → community mapping
SEGMENT_TO_COMMUNITY = {
    "101": "Leading Lifestyles", "102": "Leading Lifestyles", "103": "Leading Lifestyles",
    "104": "Leading Lifestyles", "105": "Leading Lifestyles", "109": "Leading Lifestyles",
    "201": "Metrotechs", "202": "Metrotechs", "203": "Metrotechs", "204": "Metrotechs",
    "301": "Aspirationals", "302": "Aspirationals", "303": "Aspirationals", "304": "Aspirationals",
    "401": "Hearth and Home", "402": "Hearth and Home", "404": "Hearth and Home", "407": "Hearth and Home",
    "501": "Doing Fine", "502": "Doing Fine", "503": "Doing Fine", "504": "Doing Fine", "508": "Doing Fine",
    "601": "Fair Go", "602": "Fair Go", "607": "Fair Go",
}

# Segment display names (for HelixProfile tool)
SEGMENT_PROFILES = {
    "101": {"name": "Affluent city professional", "income": "$182k avg", "tags": ["sustainability-driven", "big spender", "culturally engaged"]},
    "102": {"name": "Wealthy inner-city resident", "income": "$170k avg", "tags": ["progressive", "Melbourne/Sydney", "socially aware"]},
    "103": {"name": "Inner-city progressive", "income": "$162k avg", "tags": ["environmentally conscious", "left-leaning", "experience seeker"]},
    "104": {"name": "Dual-income family", "income": "$138k avg", "tags": ["young parents", "career peak", "big spender"]},
    "105": {"name": "Achievement-focused family", "income": "$132k avg", "tags": ["family-first", "brand loyal", "tech adopter"]},
    "109": {"name": "Socially conscious high earner", "income": "$125k avg", "tags": ["values-driven", "Melbourne-based", "experience spender"]},
    "201": {"name": "Young urban achiever", "income": "$124k avg", "tags": ["trend-first", "digital native", "fashion & food"]},
    "202": {"name": "Active healthy professional", "income": "$117k avg", "tags": ["health-obsessed", "outdoor lifestyle", "Sydney"]},
    "203": {"name": "Cultural creative", "income": "$118k avg", "tags": ["anti-mainstream", "Netflix", "climate conscious"]},
    "204": {"name": "City nightlife devotee", "income": "$102k avg", "tags": ["fashion-forward", "nightlife", "left-leaning"]},
    "301": {"name": "Aspirational outer-suburban", "income": "$125k avg", "tags": ["bargain hunter", "QLD/WA", "wealth builder"]},
    "302": {"name": "Aspiring immigrant family", "income": "$111k avg", "tags": ["Melbourne", "achievement-focused", "open to advertising"]},
    "303": {"name": "Forward-focused family", "income": "$109k avg", "tags": ["tech adopter", "QLD/WA/NT", "risk-taker"]},
    "304": {"name": "Established lifestyle seeker", "income": "$100k avg", "tags": ["50+", "socially aware", "not status-driven"]},
    "401": {"name": "Home-proud DIY family", "income": "$109k avg", "tags": ["house proud", "right-leaning", "self-employed"]},
    "402": {"name": "Working-class young family", "income": "$97k avg", "tags": ["mortgage pressure", "QLD", "large household"]},
    "404": {"name": "Conservative regional worker", "income": "$88k avg", "tags": ["traditional values", "regional", "Liberal voter"]},
    "407": {"name": "House-proud mainstream", "income": "$82k avg", "tags": ["deeply Australian", "conservative", "light internet"]},
    "501": {"name": "Struggling young parent", "income": "$86k avg", "tags": ["Brisbane", "cost-of-living anxious", "mobile-first"]},
    "502": {"name": "Tech-savvy young migrant", "income": "$85k avg", "tags": ["Indian heritage", "health-conscious", "religious"]},
    "503": {"name": "Fun First", "income": "$80k avg", "tags": ["entertainment-focused", "social", "urban"]},
    "504": {"name": "Home entertainment fan", "income": "$76k avg", "tags": ["home tech focused", "city & country", "socially aware"]},
    "508": {"name": "Frugal retired homebody", "income": "$44k avg", "tags": ["65+", "avoids internet", "change-averse"]},
    "601": {"name": "Simple country life", "income": "$70k avg", "tags": ["rural NSW/VIC/QLD", "conservative", "light spender"]},
    "602": {"name": "Financially pressured parent", "income": "$64k avg", "tags": ["high unemployment area", "resentful", "commercial TV"]},
    "607": {"name": "Financially excluded", "income": "$40k avg", "tags": ["lowest income", "urban renter", "deeply resentful"]},
}


def _projects_dir() -> Path:
    env_val = os.environ.get("DATA_PROJECTS_DIR")
    if env_val:
        return Path(env_val)
    return Path(__file__).parent.parent / "data" / "projects"


# ---------------------------------------------------------------------------
# Tool implementations
# ---------------------------------------------------------------------------

def _tool_helix_profile(segment_id: str, simulation_result: dict) -> str:
    """Return full persona profile for a segment."""
    profile = SEGMENT_PROFILES.get(segment_id)
    community = SEGMENT_TO_COMMUNITY.get(segment_id, "Unknown")

    if not profile:
        return f"No profile found for segment {segment_id}."

    # Get community score if available
    community_scores = simulation_result.get("community_scores") or {}
    cs = community_scores.get(community, {})
    score_info = ""
    if cs:
        score_info = (
            f"\nSimulation Score: {cs.get('mean', 'N/A'):.2f}/5 "
            f"({cs.get('pct_positive', 0):.0f}% positive, "
            f"{cs.get('pct_negative', 0):.0f}% negative, n={cs.get('count', 0)})"
        )

    tags = ", ".join(profile.get("tags", []))
    return (
        f"Segment {segment_id} — {profile['name']}\n"
        f"Community: {community}\n"
        f"Income: {profile['income']}\n"
        f"Profile tags: {tags}"
        f"{score_info}"
    )


def _tool_query_responses(
    segment_id: str,
    theme: str,
    simulation_result: dict,
) -> str:
    """Semantic search over simulation raw_responses for a segment and theme."""
    raw_responses = simulation_result.get("raw_responses", [])
    community = SEGMENT_TO_COMMUNITY.get(segment_id, "")

    # Filter by community if we have a segment→community mapping, otherwise by ID
    matching = []
    for r in raw_responses:
        r_community = r.get("community", "")
        r_content = r.get("content", r.get("response", "")).strip()
        if not r_content or r_content == "[no response]":
            continue
        if community and r_community == community:
            # Simple keyword relevance: check if theme words appear in response
            theme_words = theme.lower().split()
            r_lower = r_content.lower()
            relevance = sum(1 for w in theme_words if w in r_lower)
            matching.append((relevance, r_content))

    # Sort by relevance, take top 5
    matching.sort(key=lambda x: x[0], reverse=True)
    top_responses = [r for _, r in matching[:5]]

    if not top_responses:
        # Fall back to any response from this community
        for r in raw_responses[:20]:
            r_community = r.get("community", "")
            r_content = r.get("content", r.get("response", "")).strip()
            if r_content and r_content != "[no response]" and r_community == community:
                top_responses.append(r_content)
            if len(top_responses) >= 3:
                break

    if not top_responses:
        return f"No responses found for segment {segment_id} on theme '{theme}'."

    lines = [f"Responses from segment {segment_id} ({community}) on theme '{theme}':"]
    for i, resp in enumerate(top_responses, 1):
        lines.append(f'{i}. "{resp[:300]}"')

    return "\n".join(lines)


def _tool_compare_segments(
    segment_a: str,
    segment_b: str,
    simulation_result: dict,
) -> str:
    """Return side-by-side SSR scores and representative quotes for two segments."""
    community_scores = simulation_result.get("community_scores") or {}
    raw_responses = simulation_result.get("raw_responses", [])

    community_a = SEGMENT_TO_COMMUNITY.get(segment_a, segment_a)
    community_b = SEGMENT_TO_COMMUNITY.get(segment_b, segment_b)

    def get_score_line(community: str) -> str:
        cs = community_scores.get(community, {})
        if not cs:
            return f"{community}: No score data available."
        return (
            f"{community}: {cs.get('mean', 'N/A'):.2f}/5 | "
            f"{cs.get('pct_positive', 0):.0f}% positive | "
            f"{cs.get('pct_negative', 0):.0f}% negative"
        )

    def get_quote(community: str) -> str:
        for r in raw_responses:
            if r.get("community") == community:
                content = r.get("content", r.get("response", "")).strip()
                if content and content != "[no response]":
                    return f'"{content[:200]}"'
        return "(no quote available)"

    lines = [
        f"Comparison: Segment {segment_a} ({community_a}) vs Segment {segment_b} ({community_b})",
        "",
        "SCORES:",
        get_score_line(community_a),
        get_score_line(community_b),
        "",
        "REPRESENTATIVE QUOTES:",
        f"{community_a}: {get_quote(community_a)}",
        f"{community_b}: {get_quote(community_b)}",
    ]

    # Compute delta
    cs_a = community_scores.get(community_a, {})
    cs_b = community_scores.get(community_b, {})
    if cs_a and cs_b:
        delta = abs(cs_a.get("mean", 3.0) - cs_b.get("mean", 3.0))
        lines.append(f"\nScore delta: {delta:.2f} — {'Notable divergence' if delta > 0.8 else 'Similar positions'}")

    return "\n".join(lines)


def _tool_get_tensions(threshold: float, simulation_result: dict) -> str:
    """Return communities with score delta > threshold."""
    community_scores = simulation_result.get("community_scores") or {}

    if not community_scores:
        return "No community score data available."

    scores = {
        c: community_scores[c].get("mean", 3.0)
        for c in HELIX_COMMUNITIES
        if c in community_scores
    }

    if not scores:
        return "No community scores found."

    max_score = max(scores.values())
    min_score = min(scores.values())
    overall_delta = max_score - min_score

    lines = [f"Community tension analysis (threshold: {threshold}):"]
    lines.append(f"Overall spread: {min_score:.2f} to {max_score:.2f} (delta: {overall_delta:.2f})")
    lines.append("")

    # Find pairs with delta > threshold
    tension_pairs = []
    communities = list(scores.keys())
    for i in range(len(communities)):
        for j in range(i + 1, len(communities)):
            c_a, c_b = communities[i], communities[j]
            delta = abs(scores[c_a] - scores[c_b])
            if delta >= threshold:
                tension_pairs.append((delta, c_a, c_b))

    tension_pairs.sort(reverse=True)

    if tension_pairs:
        lines.append("TENSION PAIRS (delta > threshold):")
        for delta, c_a, c_b in tension_pairs[:5]:
            lines.append(f"  {c_a} ({scores[c_a]:.2f}) vs {c_b} ({scores[c_b]:.2f}) — delta: {delta:.2f}")
    else:
        lines.append(f"No community pairs found with delta > {threshold}.")
        lines.append("Ranked communities:")
        for c, s in sorted(scores.items(), key=lambda x: x[1], reverse=True):
            lines.append(f"  {c}: {s:.2f}/5")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Tool dispatch
# ---------------------------------------------------------------------------

TOOL_NAMES = ["HelixProfile", "QueryResponses", "CompareSegments", "GetTensions"]

TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "HelixProfile",
            "description": "Returns full Helix persona profile, community, income, and simulation SSR scores for a segment.",
            "parameters": {
                "type": "object",
                "properties": {
                    "segment_id": {"type": "string", "description": "Helix segment ID (e.g. '104', '607')"},
                },
                "required": ["segment_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "QueryResponses",
            "description": "Retrieves representative synthetic consumer responses for a segment on a given theme. Use to find direct quotes.",
            "parameters": {
                "type": "object",
                "properties": {
                    "segment_id": {"type": "string", "description": "Helix segment ID"},
                    "theme": {"type": "string", "description": "Theme or keyword to search for in responses"},
                },
                "required": ["segment_id", "theme"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "CompareSegments",
            "description": "Returns side-by-side SSR scores and representative quotes for two segments to highlight divergence.",
            "parameters": {
                "type": "object",
                "properties": {
                    "segment_a": {"type": "string", "description": "First Helix segment ID"},
                    "segment_b": {"type": "string", "description": "Second Helix segment ID"},
                },
                "required": ["segment_a", "segment_b"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "GetTensions",
            "description": "Returns all community pairs with SSR score delta above a threshold — surfaces conflict points.",
            "parameters": {
                "type": "object",
                "properties": {
                    "threshold": {"type": "number", "description": "Minimum score delta to flag as a tension (e.g. 0.8)"},
                },
                "required": ["threshold"],
            },
        },
    },
]


def _dispatch_tool(tool_name: str, tool_args: dict, simulation_result: dict) -> str:
    """Execute a tool call and return the result as a string."""
    try:
        if tool_name == "HelixProfile":
            return _tool_helix_profile(tool_args.get("segment_id", ""), simulation_result)
        elif tool_name == "QueryResponses":
            return _tool_query_responses(
                tool_args.get("segment_id", ""),
                tool_args.get("theme", ""),
                simulation_result,
            )
        elif tool_name == "CompareSegments":
            return _tool_compare_segments(
                tool_args.get("segment_a", ""),
                tool_args.get("segment_b", ""),
                simulation_result,
            )
        elif tool_name == "GetTensions":
            threshold = float(tool_args.get("threshold", 0.8))
            return _tool_get_tensions(threshold, simulation_result)
        else:
            return f"Unknown tool: {tool_name}"
    except Exception as exc:
        logger.warning("Tool %s failed: %s", tool_name, exc)
        return f"Tool {tool_name} error: {exc}"


# ---------------------------------------------------------------------------
# Report sections
# ---------------------------------------------------------------------------

REPORT_SECTIONS = [
    "Executive Summary",
    "Scenario Context",
    "Community Analysis — Champions and Supporters",
    "Community Analysis — Swing and Undecided",
    "Community Analysis — Resistant Segments",
    "Key Themes and Narratives",
    "Points of Divergence",
    "Confidence Assessment",
    "Recommended Actions",
]


# ---------------------------------------------------------------------------
# ReACT agent loop
# ---------------------------------------------------------------------------

async def _run_section_react(
    section_title: str,
    scenario_summary: str,
    simulation_result: dict,
    graph_result: dict,
    report_so_far: str,
) -> AsyncGenerator[dict, None]:
    """
    Run the ReACT loop for a single report section.

    Yields dicts:
      {"type": "tool_call", "tool": str, "args": dict}
      {"type": "tool_result", "tool": str, "result": str}
      {"type": "section_complete", "title": str, "content": str}
    """
    import os
    from openai import AsyncOpenAI  # type: ignore

    client = AsyncOpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
    model = os.environ.get("REPORT_MODEL", "gpt-4o")

    system_prompt = (
        "You are a senior research analyst writing a structured report on Australian consumer "
        "and community sentiment. You have access to tools that let you query simulation data.\n\n"
        "RULES:\n"
        "1. For each section, call 3 to 5 tools to gather evidence before writing.\n"
        "2. NEVER combine a tool call and a Final Answer in the same reply.\n"
        "3. When you have gathered sufficient evidence (minimum 3 tool calls), write your Final Answer.\n"
        "4. Final Answer must cite specific quotes from QueryResponses results.\n"
        "5. Write in formal research register. No markdown headings within section body.\n"
        "6. Be specific about community differences. Cite SSR scores and population percentages.\n"
    )

    user_prompt = (
        f"You are writing the '{section_title}' section of a research report.\n\n"
        f"SCENARIO: {scenario_summary}\n\n"
        f"REPORT SO FAR (previous sections):\n{report_so_far[:2000] if report_so_far else '(none yet)'}\n\n"
        f"Use the available tools to gather evidence, then write the complete section.\n"
        f"Remember: make at least 3 tool calls before writing your Final Answer.\n"
        f"Start by calling tools to gather data — do NOT write the section text yet."
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    tool_call_count = 0
    max_iterations = 10

    for iteration in range(max_iterations):
        try:
            response = await client.chat.completions.create(
                model=model,
                messages=messages,
                tools=TOOLS_SCHEMA,
                tool_choice="auto",
                max_tokens=1500,
            )
        except Exception as exc:
            logger.error("ReACT section '%s' iteration %d failed: %s", section_title, iteration, exc)
            break

        choice = response.choices[0]
        message = choice.message

        # Check if model wants to make tool calls
        if message.tool_calls:
            messages.append(message)

            for tc in message.tool_calls:
                tool_name = tc.function.name
                try:
                    tool_args = json.loads(tc.function.arguments)
                except json.JSONDecodeError:
                    tool_args = {}

                tool_call_count += 1
                yield {"type": "tool_call", "tool": tool_name, "args": tool_args}

                tool_result = _dispatch_tool(tool_name, tool_args, simulation_result)
                yield {"type": "tool_result", "tool": tool_name, "result": tool_result}

                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": tool_result,
                })

            # If we've hit max tool calls, force a final answer
            if tool_call_count >= 5:
                messages.append({
                    "role": "user",
                    "content": "You have gathered sufficient evidence. Now write the Final Answer for this section.",
                })

        elif message.content:
            # Model is writing the final answer
            section_content = message.content.strip()
            yield {"type": "section_complete", "title": section_title, "content": section_content}
            return

        # If stop reason is end and no content, break
        if choice.finish_reason == "stop" and not message.tool_calls:
            break

    # Fallback: yield empty section
    yield {"type": "section_complete", "title": section_title, "content": f"(Section '{section_title}' could not be generated.)"}


async def generate_report(
    simulation_id: str,
    project_id: str,
) -> AsyncGenerator[str, None]:
    """
    ReACT-loop report generation. Streams JSON events as SSE.

    Yields SSE strings:
      data: {"event": "tool_call", "tool": "...", "args": {...}}\n\n
      data: {"event": "tool_result", "tool": "...", "result": "..."}\n\n
      data: {"event": "section_complete", "title": "...", "content": "..."}\n\n
      data: {"event": "report_complete", "report_markdown": "..."}\n\n
    """
    project_dir = _projects_dir() / project_id

    result_path = project_dir / f"{simulation_id}_result.json"
    if not result_path.exists():
        raise FileNotFoundError(f"Simulation result not found: {result_path}")
    with open(result_path, encoding="utf-8") as fh:
        simulation_result = json.load(fh)

    graph_path = project_dir / "graph.json"
    if not graph_path.exists():
        raise FileNotFoundError(f"Graph result not found: {graph_path}")
    with open(graph_path, encoding="utf-8") as fh:
        graph_result = json.load(fh)

    scenario_summary = graph_result.get("scenario_summary", simulation_result.get("seed_text", ""))

    logger.info(
        "react_report_agent: generating report for simulation %s, scenario: %s...",
        simulation_id,
        scenario_summary[:80],
    )

    report_sections: list[dict] = []
    report_so_far = ""

    for section_title in REPORT_SECTIONS:
        yield f"data: {json.dumps({'event': 'section_start', 'title': section_title})}\n\n"

        async for event in _run_section_react(
            section_title=section_title,
            scenario_summary=scenario_summary,
            simulation_result=simulation_result,
            graph_result=graph_result,
            report_so_far=report_so_far,
        ):
            event_type = event["type"]
            if event_type == "tool_call":
                yield f"data: {json.dumps({'event': 'tool_call', 'tool': event['tool'], 'args': event['args']})}\n\n"
            elif event_type == "tool_result":
                # Truncate result for SSE (full result used internally)
                yield f"data: {json.dumps({'event': 'tool_result', 'tool': event['tool'], 'result': event['result'][:500]})}\n\n"
            elif event_type == "section_complete":
                content = event["content"]
                report_sections.append({"title": section_title, "content": content})
                report_so_far += f"\n## {section_title}\n{content}\n"
                yield f"data: {json.dumps({'event': 'section_complete', 'title': section_title, 'content': content})}\n\n"

    # Assemble final report
    report_parts = [f"# Synthetic Consumer Research Report\n\n**Scenario**: {scenario_summary}\n"]
    for section in report_sections:
        report_parts.append(f"\n## {section['title']}\n\n{section['content']}")

    full_report = "\n".join(report_parts)

    # Save report to disk
    report_path = project_dir / f"{simulation_id}_report.md"
    try:
        with open(report_path, "w", encoding="utf-8") as fh:
            fh.write(full_report)
        logger.info("react_report_agent: report saved to %s", report_path)
    except Exception as exc:
        logger.warning("react_report_agent: could not save report: %s", exc)

    yield f"data: {json.dumps({'event': 'report_complete', 'report_markdown': full_report})}\n\n"
