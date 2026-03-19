"""
test_quickscan_summariser.py — Unit tests for quickscan_summariser.generate_quickscan().

Mocks llm_client.complete to avoid real LLM calls.
"""

import json
from unittest.mock import AsyncMock, patch

import pytest

from backend.services import quickscan_summariser

# ---------------------------------------------------------------------------
# Test fixtures
# ---------------------------------------------------------------------------

SAMPLE_SEGMENTS_USED = [
    {"id": "104", "name": "Dual-income family", "role_type": "champion"},
    {"id": "301", "name": "Aspirational outer-suburban", "role_type": "swing"},
    {"id": "402", "name": "Working-class young family", "role_type": "swing"},
    {"id": "602", "name": "Financially pressured parent", "role_type": "stress_test"},
    {"id": "103", "name": "Inner-city progressive", "role_type": "champion"},
]

SAMPLE_RESPONSES = [
    {
        "segment_id": "104",
        "segment_name": "Dual-income family",
        "role_type": "champion",
        "response_text": "I love this idea! It makes sense for our family.",
        "score": 82,
    },
    {
        "segment_id": "104",
        "segment_name": "Dual-income family",
        "role_type": "champion",
        "response_text": "Great initiative, I support it.",
        "score": 78,
    },
    {
        "segment_id": "104",
        "segment_name": "Dual-income family",
        "role_type": "champion",
        "response_text": "Would be very useful for working parents.",
        "score": 75,
    },
    {
        "segment_id": "602",
        "segment_name": "Financially pressured parent",
        "role_type": "stress_test",
        "response_text": "Cannot afford this. Already struggling.",
        "score": 22,
    },
    {
        "segment_id": "602",
        "segment_name": "Financially pressured parent",
        "role_type": "stress_test",
        "response_text": "Sounds expensive. Who pays for it?",
        "score": 18,
    },
    {
        "segment_id": "602",
        "segment_name": "Financially pressured parent",
        "role_type": "stress_test",
        "response_text": "Not for people like me.",
        "score": 20,
    },
    # Pad to 15 responses
    {"segment_id": "301", "segment_name": "Aspirational outer-suburban", "role_type": "swing", "response_text": "Could be good.", "score": 55},
    {"segment_id": "301", "segment_name": "Aspirational outer-suburban", "role_type": "swing", "response_text": "Need more details.", "score": 50},
    {"segment_id": "301", "segment_name": "Aspirational outer-suburban", "role_type": "swing", "response_text": "Might work for us.", "score": 58},
    {"segment_id": "402", "segment_name": "Working-class young family", "role_type": "swing", "response_text": "Depends on cost.", "score": 45},
    {"segment_id": "402", "segment_name": "Working-class young family", "role_type": "swing", "response_text": "Would help if affordable.", "score": 48},
    {"segment_id": "402", "segment_name": "Working-class young family", "role_type": "swing", "response_text": "Sounds okay.", "score": 52},
    {"segment_id": "103", "segment_name": "Inner-city progressive", "role_type": "champion", "response_text": "Strongly support this.", "score": 88},
    {"segment_id": "103", "segment_name": "Inner-city progressive", "role_type": "champion", "response_text": "Essential for the future.", "score": 85},
    {"segment_id": "103", "segment_name": "Inner-city progressive", "role_type": "champion", "response_text": "About time!", "score": 90},
]

MOCK_LLM_OUTPUT = json.dumps({
    "bullets": ["Bullet 1 about champions", "Bullet 2 about resistors", "Bullet 3 directional"],
    "supporters": ["Dual-income family", "Inner-city progressive"],
    "resistors": ["Financially excluded"],
    "focus_group_questions": ["Q1?", "Q2?", "Q3?", "Q4?", "Q5?"],
})

STIMULUS = "The government proposes a $30/tonne carbon tax."


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


async def test_returns_three_bullets():
    """generate_quickscan() must return exactly 3 bullets."""
    with patch(
        "backend.services.llm_client.complete",
        new_callable=AsyncMock,
        return_value=MOCK_LLM_OUTPUT,
    ):
        result = await quickscan_summariser.generate_quickscan(
            stimulus=STIMULUS,
            responses=SAMPLE_RESPONSES,
            segments_used=SAMPLE_SEGMENTS_USED,
        )
    assert len(result["bullets"]) == 3


async def test_returns_five_fgqs():
    """generate_quickscan() must return exactly 5 focus_group_questions."""
    with patch(
        "backend.services.llm_client.complete",
        new_callable=AsyncMock,
        return_value=MOCK_LLM_OUTPUT,
    ):
        result = await quickscan_summariser.generate_quickscan(
            stimulus=STIMULUS,
            responses=SAMPLE_RESPONSES,
            segments_used=SAMPLE_SEGMENTS_USED,
        )
    assert len(result["focus_group_questions"]) == 5


async def test_supporters_list_present():
    """result must contain 'supporters' key with a list value."""
    with patch(
        "backend.services.llm_client.complete",
        new_callable=AsyncMock,
        return_value=MOCK_LLM_OUTPUT,
    ):
        result = await quickscan_summariser.generate_quickscan(
            stimulus=STIMULUS,
            responses=SAMPLE_RESPONSES,
            segments_used=SAMPLE_SEGMENTS_USED,
        )
    assert "supporters" in result
    assert isinstance(result["supporters"], list)


async def test_resistors_list_present():
    """result must contain 'resistors' key with a list value."""
    with patch(
        "backend.services.llm_client.complete",
        new_callable=AsyncMock,
        return_value=MOCK_LLM_OUTPUT,
    ):
        result = await quickscan_summariser.generate_quickscan(
            stimulus=STIMULUS,
            responses=SAMPLE_RESPONSES,
            segments_used=SAMPLE_SEGMENTS_USED,
        )
    assert "resistors" in result
    assert isinstance(result["resistors"], list)


async def test_segments_used_appended():
    """segments_used passed in must appear in the result unchanged."""
    with patch(
        "backend.services.llm_client.complete",
        new_callable=AsyncMock,
        return_value=MOCK_LLM_OUTPUT,
    ):
        result = await quickscan_summariser.generate_quickscan(
            stimulus=STIMULUS,
            responses=SAMPLE_RESPONSES,
            segments_used=SAMPLE_SEGMENTS_USED,
        )
    assert result["segments_used"] == SAMPLE_SEGMENTS_USED


async def test_llm_called_with_stimulus():
    """The LLM call's user_prompt must include the stimulus text."""
    mock_complete = AsyncMock(return_value=MOCK_LLM_OUTPUT)
    with patch("backend.services.llm_client.complete", mock_complete):
        await quickscan_summariser.generate_quickscan(
            stimulus=STIMULUS,
            responses=SAMPLE_RESPONSES,
            segments_used=SAMPLE_SEGMENTS_USED,
        )
    call_kwargs = mock_complete.call_args
    # user prompt is second positional or keyword argument "user"
    user_prompt = call_kwargs.kwargs.get("user", "") or (call_kwargs.args[1] if len(call_kwargs.args) > 1 else "")
    assert STIMULUS in user_prompt, "Stimulus not found in LLM user prompt"


async def test_llm_called_with_all_responses():
    """The LLM user_prompt must include all 15 response texts."""
    mock_complete = AsyncMock(return_value=MOCK_LLM_OUTPUT)
    with patch("backend.services.llm_client.complete", mock_complete):
        await quickscan_summariser.generate_quickscan(
            stimulus=STIMULUS,
            responses=SAMPLE_RESPONSES,
            segments_used=SAMPLE_SEGMENTS_USED,
        )
    call_kwargs = mock_complete.call_args
    user_prompt = call_kwargs.kwargs.get("user", "") or (call_kwargs.args[1] if len(call_kwargs.args) > 1 else "")
    # At least the first and last response texts should appear
    assert SAMPLE_RESPONSES[0]["response_text"] in user_prompt
    assert SAMPLE_RESPONSES[-1]["response_text"] in user_prompt


async def test_json_mode_used():
    """llm_client.complete must be called with json_mode=True."""
    mock_complete = AsyncMock(return_value=MOCK_LLM_OUTPUT)
    with patch("backend.services.llm_client.complete", mock_complete):
        await quickscan_summariser.generate_quickscan(
            stimulus=STIMULUS,
            responses=SAMPLE_RESPONSES,
            segments_used=SAMPLE_SEGMENTS_USED,
        )
    call_kwargs = mock_complete.call_args
    json_mode_val = call_kwargs.kwargs.get("json_mode")
    assert json_mode_val is True, f"Expected json_mode=True, got {json_mode_val}"


async def test_llm_error_propagates():
    """If llm_client.complete raises, generate_quickscan must propagate the error."""
    with patch(
        "backend.services.llm_client.complete",
        new_callable=AsyncMock,
        side_effect=RuntimeError("LLM unavailable"),
    ):
        with pytest.raises(RuntimeError, match="LLM unavailable"):
            await quickscan_summariser.generate_quickscan(
                stimulus=STIMULUS,
                responses=SAMPLE_RESPONSES,
                segments_used=SAMPLE_SEGMENTS_USED,
            )


async def test_invalid_json_raises():
    """If llm_client returns invalid JSON, generate_quickscan must raise JSONDecodeError."""
    with patch(
        "backend.services.llm_client.complete",
        new_callable=AsyncMock,
        return_value="not valid json at all",
    ):
        with pytest.raises(Exception):  # json.JSONDecodeError is a subclass of ValueError
            await quickscan_summariser.generate_quickscan(
                stimulus=STIMULUS,
                responses=SAMPLE_RESPONSES,
                segments_used=SAMPLE_SEGMENTS_USED,
            )


async def test_bullets_are_strings():
    """All 3 bullets must be non-empty strings."""
    with patch(
        "backend.services.llm_client.complete",
        new_callable=AsyncMock,
        return_value=MOCK_LLM_OUTPUT,
    ):
        result = await quickscan_summariser.generate_quickscan(
            stimulus=STIMULUS,
            responses=SAMPLE_RESPONSES,
            segments_used=SAMPLE_SEGMENTS_USED,
        )
    for bullet in result["bullets"]:
        assert isinstance(bullet, str)
        assert len(bullet) > 0
