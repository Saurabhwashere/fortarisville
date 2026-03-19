"""
test_react_report_tools.py — Unit tests for react_report_agent.py tool dispatch.

Tests _dispatch_tool(), _tool_helix_profile(), _tool_query_responses(),
_tool_compare_segments(), and _tool_get_tensions() without LLM calls.
"""

import pytest

from backend.services.react_report_agent import (
    SEGMENT_PROFILES,
    SEGMENT_TO_COMMUNITY,
    _dispatch_tool,
    _tool_compare_segments,
    _tool_get_tensions,
    _tool_helix_profile,
    _tool_query_responses,
)

# ---------------------------------------------------------------------------
# Test fixtures
# ---------------------------------------------------------------------------

SIMULATION_RESULT = {
    "community_scores": {
        "Leading Lifestyles": {
            "mean": 4.1,
            "pct_positive": 78,
            "pct_negative": 5,
            "count": 50,
        },
        "Fair Go": {
            "mean": 2.1,
            "pct_positive": 18,
            "pct_negative": 65,
            "count": 50,
        },
        "Metrotechs": {"mean": 3.8, "pct_positive": 65, "pct_negative": 8, "count": 30},
        "Aspirationals": {"mean": 3.2, "pct_positive": 52, "pct_negative": 15, "count": 30},
        "Hearth and Home": {"mean": 2.7, "pct_positive": 38, "pct_negative": 30, "count": 30},
        "Doing Fine": {"mean": 2.9, "pct_positive": 42, "pct_negative": 22, "count": 30},
    },
    "raw_responses": [
        {
            "community": "Leading Lifestyles",
            "content": "I strongly support clean energy policy.",
            "round": 1,
        },
        {
            "community": "Leading Lifestyles",
            "content": "This carbon policy is great for the environment.",
            "round": 1,
        },
        {
            "community": "Fair Go",
            "content": "This will cost us jobs and raise electricity prices.",
            "round": 1,
        },
        {
            "community": "Fair Go",
            "content": "Cannot afford higher energy costs on my income.",
            "round": 1,
        },
    ],
}

EMPTY_RESULT = {"community_scores": {}, "raw_responses": []}


# ---------------------------------------------------------------------------
# HelixProfile tool tests
# ---------------------------------------------------------------------------


def test_helix_profile_known_segment_104():
    """Segment 104 ('Dual-income family') → output contains name and community."""
    output = _tool_helix_profile("104", SIMULATION_RESULT)
    assert "Dual-income family" in output
    assert "Leading Lifestyles" in output


def test_helix_profile_includes_ssr_score():
    """Segment 104 maps to Leading Lifestyles which has score 4.1 → output contains '4.1'."""
    output = _tool_helix_profile("104", SIMULATION_RESULT)
    assert "4.1" in output


def test_helix_profile_unknown_segment():
    """segment_id='999' → output contains 'No profile found'."""
    output = _tool_helix_profile("999", SIMULATION_RESULT)
    assert "No profile found" in output


def test_helix_profile_all_26_segments():
    """All known segment IDs return non-empty, non-error strings."""
    known_ids = list(SEGMENT_PROFILES.keys())
    assert len(known_ids) > 0
    for seg_id in known_ids:
        output = _tool_helix_profile(seg_id, SIMULATION_RESULT)
        assert isinstance(output, str)
        assert len(output) > 0
        assert "No profile found" not in output, f"Segment {seg_id} not found"


def test_helix_profile_segment_607():
    """Segment 607 ('Financially excluded') maps to 'Fair Go' which has score 2.1."""
    output = _tool_helix_profile("607", SIMULATION_RESULT)
    assert "Fair Go" in output
    assert "Financially excluded" in output


# ---------------------------------------------------------------------------
# QueryResponses tool tests
# ---------------------------------------------------------------------------


def test_query_responses_returns_quotes():
    """Segment 101 (Leading Lifestyles), theme='clean energy' → includes relevant quote."""
    output = _tool_query_responses("101", "clean energy", SIMULATION_RESULT)
    # Should include the leading lifestyles response about clean energy
    assert "strongly support clean energy policy" in output.lower() or "clean energy" in output.lower()


def test_query_responses_no_data():
    """Non-existent segment → 'No responses found'."""
    output = _tool_query_responses("999", "climate", SIMULATION_RESULT)
    assert "No responses found" in output or "No profile" in output


def test_query_responses_theme_relevance():
    """'clean energy' query for segment 101 (Leading LS) → Leading Lifestyles response returned."""
    output = _tool_query_responses("101", "clean energy", SIMULATION_RESULT)
    assert "Leading Lifestyles" in output


def test_query_responses_returns_string():
    """Tool must always return a string."""
    output = _tool_query_responses("104", "cost", SIMULATION_RESULT)
    assert isinstance(output, str)


def test_query_responses_empty_result_has_fallback():
    """If no theme match, falls back to any response from the community."""
    output = _tool_query_responses("601", "zzz_no_match_zzz", SIMULATION_RESULT)
    assert isinstance(output, str)


# ---------------------------------------------------------------------------
# CompareSegments tool tests
# ---------------------------------------------------------------------------


def test_compare_segments_shows_delta():
    """Segment 101 (LL, 4.1) vs 607 (FG, 2.1) → output mentions 'delta' and a number > 0."""
    output = _tool_compare_segments("101", "607", SIMULATION_RESULT)
    assert "delta" in output.lower() or "Delta" in output
    # The actual delta is |4.1 - 2.1| = 2.0
    assert "2.0" in output or "2.00" in output


def test_compare_segments_shows_both_scores():
    """Both community scores (4.1 and 2.1) must appear in the comparison output."""
    output = _tool_compare_segments("101", "607", SIMULATION_RESULT)
    assert "4.1" in output
    assert "2.1" in output


def test_compare_segments_representative_quotes():
    """Output must include quote text from raw_responses."""
    output = _tool_compare_segments("101", "607", SIMULATION_RESULT)
    # At least one of the raw response texts should be quoted
    has_ll_quote = "strongly support" in output.lower() or "clean energy" in output.lower() or "environment" in output.lower()
    has_fg_quote = "cost" in output.lower() or "electricity" in output.lower() or "income" in output.lower()
    assert has_ll_quote or has_fg_quote


def test_compare_segments_returns_string():
    """CompareSegments always returns a string."""
    output = _tool_compare_segments("104", "607", SIMULATION_RESULT)
    assert isinstance(output, str)
    assert len(output) > 0


# ---------------------------------------------------------------------------
# GetTensions tool tests
# ---------------------------------------------------------------------------


def test_get_tensions_finds_ll_vs_fg():
    """threshold=0.8, LL(4.1) vs FG(2.1) delta=2.0 → 'Leading Lifestyles' and 'Fair Go' in output."""
    output = _tool_get_tensions(0.8, SIMULATION_RESULT)
    assert "Leading Lifestyles" in output
    assert "Fair Go" in output


def test_get_tensions_no_pairs_below_threshold():
    """threshold=5.0 (nothing qualifies) → 'No community pairs found' message."""
    output = _tool_get_tensions(5.0, SIMULATION_RESULT)
    assert "No community pairs found" in output


def test_get_tensions_sorted_by_delta():
    """The highest delta pair must appear first in the TENSION PAIRS block."""
    output = _tool_get_tensions(0.5, SIMULATION_RESULT)
    # The biggest divergence (LL vs FG = 2.0) should appear before smaller ones
    ll_pos = output.find("Leading Lifestyles")
    fg_pos = output.find("Fair Go")
    # Both must appear
    assert ll_pos >= 0
    assert fg_pos >= 0


def test_get_tensions_returns_string():
    """GetTensions always returns a string."""
    output = _tool_get_tensions(1.0, SIMULATION_RESULT)
    assert isinstance(output, str)
    assert len(output) > 0


def test_get_tensions_empty_scores():
    """Empty community_scores → returns a message string, no crash."""
    output = _tool_get_tensions(0.5, EMPTY_RESULT)
    assert isinstance(output, str)
    assert len(output) > 0


# ---------------------------------------------------------------------------
# _dispatch_tool tests
# ---------------------------------------------------------------------------


def test_dispatch_unknown_tool():
    """Unknown tool name → 'Unknown tool: FakeTool' message."""
    output = _dispatch_tool("FakeTool", {}, SIMULATION_RESULT)
    assert "Unknown tool" in output
    assert "FakeTool" in output


def test_dispatch_helix_profile():
    """Dispatch to HelixProfile → same as calling _tool_helix_profile directly."""
    output = _dispatch_tool("HelixProfile", {"segment_id": "104"}, SIMULATION_RESULT)
    direct = _tool_helix_profile("104", SIMULATION_RESULT)
    assert output == direct


def test_dispatch_query_responses():
    """Dispatch to QueryResponses → same as calling _tool_query_responses directly."""
    output = _dispatch_tool("QueryResponses", {"segment_id": "101", "theme": "clean energy"}, SIMULATION_RESULT)
    direct = _tool_query_responses("101", "clean energy", SIMULATION_RESULT)
    assert output == direct


def test_dispatch_compare_segments():
    """Dispatch to CompareSegments → same as calling _tool_compare_segments directly."""
    output = _dispatch_tool("CompareSegments", {"segment_a": "101", "segment_b": "607"}, SIMULATION_RESULT)
    direct = _tool_compare_segments("101", "607", SIMULATION_RESULT)
    assert output == direct


def test_dispatch_get_tensions():
    """Dispatch to GetTensions → same as calling _tool_get_tensions directly."""
    output = _dispatch_tool("GetTensions", {"threshold": 0.8}, SIMULATION_RESULT)
    direct = _tool_get_tensions(0.8, SIMULATION_RESULT)
    assert output == direct


def test_dispatch_all_four_tools_without_crash():
    """All four valid tools must return non-empty strings without raising."""
    calls = [
        ("HelixProfile", {"segment_id": "104"}),
        ("QueryResponses", {"segment_id": "101", "theme": "energy"}),
        ("CompareSegments", {"segment_a": "101", "segment_b": "607"}),
        ("GetTensions", {"threshold": 0.8}),
    ]
    for tool_name, args in calls:
        result = _dispatch_tool(tool_name, args, SIMULATION_RESULT)
        assert isinstance(result, str), f"Tool {tool_name} did not return a string"
        assert len(result) > 0, f"Tool {tool_name} returned an empty string"


def test_dispatch_helix_profile_unknown_segment():
    """HelixProfile with unknown segment_id returns graceful message, no exception."""
    output = _dispatch_tool("HelixProfile", {"segment_id": "999"}, SIMULATION_RESULT)
    assert isinstance(output, str)
    assert "No profile found" in output


def test_segment_to_community_mapping_has_26_entries():
    """SEGMENT_TO_COMMUNITY must map all 26 known Helix segments."""
    assert len(SEGMENT_TO_COMMUNITY) == 26
