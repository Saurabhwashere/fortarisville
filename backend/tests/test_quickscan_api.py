"""
test_quickscan_api.py — SSE integration tests for POST /api/quickscan.

Mocks segment_suggester, load_personas, simulate_one_segment, and
quickscan_summariser at their usage points so no real LLM calls are made.
The TestClient synchronously consumes the full SSE stream.
"""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.tests.helpers import events_of_type, first_event, parse_sse_text

# ---------------------------------------------------------------------------
# Shared mock data
# ---------------------------------------------------------------------------

MOCK_SEGMENTS_RESULT = {
    "type": "segments",
    "segments": [
        {"id": "104", "role_type": "champion", "reason": "High income, family-oriented"},
        {"id": "301", "role_type": "swing", "reason": "Aspirational outer-suburban"},
        {"id": "402", "role_type": "swing", "reason": "Working-class family"},
        {"id": "602", "role_type": "stress_test", "reason": "Financially pressured"},
        {"id": "103", "role_type": "champion", "reason": "Progressive inner-city"},
    ],
}

MOCK_PERSONAS = {
    "104": {"display_name": "Dual-income family", "role_type": "champion"},
    "301": {"display_name": "Aspirational outer-suburban", "role_type": "swing"},
    "402": {"display_name": "Working-class young family", "role_type": "swing"},
    "602": {"display_name": "Financially pressured parent", "role_type": "stress_test"},
    "103": {"display_name": "Inner-city progressive", "role_type": "champion"},
}

MOCK_QUICKSCAN_RESULT = {
    "bullets": ["Bullet 1", "Bullet 2", "Bullet 3"],
    "supporters": ["Dual-income family"],
    "resistors": ["Financially pressured parent"],
    "focus_group_questions": ["Q1?", "Q2?", "Q3?", "Q4?", "Q5?"],
    "segments_used": [{"id": "104", "name": "Dual-income family", "role_type": "champion"}],
}


def _make_sse(event: str, data: dict) -> str:
    return f"data: {json.dumps({'event': event, **data})}\n\n"


async def _mock_simulate_one_segment(seg_id, persona, stimulus, category, questions, respondents_per_segment, queue):
    """Mock that puts one response event into the queue and returns a result tuple."""
    await queue.put(_make_sse("segment_start", {
        "segment_id": seg_id,
        "segment_name": persona.get("display_name", seg_id),
    }))
    await queue.put(_make_sse("response", {
        "segment_id": seg_id,
        "segment_name": persona.get("display_name", seg_id),
        "response_text": "Test synthetic response",
        "score": 75,
    }))
    await queue.put(_make_sse("segment_complete", {
        "segment_id": seg_id,
        "segment_name": persona.get("display_name", seg_id),
        "final_score": 75,
    }))
    return (seg_id, 75, "Test synthetic response")


# ---------------------------------------------------------------------------
# Helper: run a quickscan with all services mocked
# ---------------------------------------------------------------------------

def _run_quickscan_mocked(brief: str = "Carbon tax policy", category: str = "General", **overrides):
    suggest_mock = AsyncMock(return_value=overrides.get("suggest_result", MOCK_SEGMENTS_RESULT))
    summariser_mock = AsyncMock(return_value=overrides.get("quickscan_result", MOCK_QUICKSCAN_RESULT))
    simulate_mock = AsyncMock(side_effect=_mock_simulate_one_segment)

    with (
        patch("backend.services.segment_suggester.suggest_segments", suggest_mock),
        patch("backend.api.quickscan.load_personas", return_value=overrides.get("personas", MOCK_PERSONAS)),
        patch("backend.api.quickscan.simulate_one_segment", simulate_mock),
        patch("backend.services.quickscan_summariser.generate_quickscan", summariser_mock),
    ):
        with TestClient(app) as client:
            response = client.post(
                "/api/quickscan",
                json={"brief": brief, "category": category},
            )
    return response


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_quickscan_empty_brief_422():
    """POST with empty body → 422 Unprocessable Entity."""
    with TestClient(app) as client:
        response = client.post("/api/quickscan", json={})
    assert response.status_code == 422


def test_quickscan_stream_ends_with_done():
    """The last parsed event from the SSE stream must be the done sentinel."""
    response = _run_quickscan_mocked()
    assert response.status_code == 200
    body = response.text
    # Done sentinel: {"done": true}
    assert '"done": true' in body or '"done":true' in body


def test_quickscan_status_events_in_order():
    """Status phases must arrive in order: selecting_segments → simulating → generating."""
    response = _run_quickscan_mocked()
    events = parse_sse_text(response.text)
    status_events = events_of_type(events, "status")
    phases = [e["phase"] for e in status_events if "phase" in e]
    expected_order = ["selecting_segments", "simulating", "generating"]
    # Every expected phase must appear in the correct relative order
    last_idx = -1
    for phase in expected_order:
        if phase not in phases:
            continue
        idx = phases.index(phase, last_idx + 1)
        assert idx > last_idx, f"Phase '{phase}' out of order in {phases}"
        last_idx = idx


def test_quickscan_segments_selected_event_present():
    """A 'segments_selected' event must be present with a non-empty 'segments' list."""
    response = _run_quickscan_mocked()
    events = parse_sse_text(response.text)
    seg_event = first_event(events, "segments_selected")
    assert seg_event is not None, "No 'segments_selected' event found"
    assert isinstance(seg_event.get("segments"), list)
    assert len(seg_event["segments"]) >= 1


def test_quickscan_result_event_present():
    """A 'quickscan_result' event must appear in the stream."""
    response = _run_quickscan_mocked()
    events = parse_sse_text(response.text)
    result_event = first_event(events, "quickscan_result")
    assert result_event is not None, "No 'quickscan_result' event found"


def test_quickscan_result_has_bullets():
    """quickscan_result.bullets must have exactly 3 items."""
    response = _run_quickscan_mocked()
    events = parse_sse_text(response.text)
    result_event = first_event(events, "quickscan_result")
    assert result_event is not None
    assert len(result_event.get("bullets", [])) == 3


def test_quickscan_result_has_fgqs():
    """quickscan_result.focus_group_questions must have exactly 5 items."""
    response = _run_quickscan_mocked()
    events = parse_sse_text(response.text)
    result_event = first_event(events, "quickscan_result")
    assert result_event is not None
    assert len(result_event.get("focus_group_questions", [])) == 5


def test_quickscan_response_events_present():
    """At least 1 'response' event must appear in the stream (from simulate_one_segment)."""
    response = _run_quickscan_mocked()
    events = parse_sse_text(response.text)
    response_events = events_of_type(events, "response")
    assert len(response_events) >= 1


def test_quickscan_fallback_on_question_type():
    """When suggest_segments returns type='question', default 5 segments are used."""
    question_result = {"type": "question", "question": "What industry?"}
    response = _run_quickscan_mocked(suggest_result=question_result)
    events = parse_sse_text(response.text)
    seg_event = first_event(events, "segments_selected")
    assert seg_event is not None, "No 'segments_selected' event found in fallback path"
    assert len(seg_event.get("segments", [])) == 5


def test_quickscan_no_error_event_on_success():
    """On the happy path there must be no 'error' event."""
    response = _run_quickscan_mocked()
    events = parse_sse_text(response.text)
    error_events = events_of_type(events, "error")
    assert len(error_events) == 0


def test_quickscan_error_event_on_llm_failure():
    """When generate_quickscan raises, an 'error' event must appear in the stream."""
    suggest_mock = AsyncMock(return_value=MOCK_SEGMENTS_RESULT)
    summariser_mock = AsyncMock(side_effect=RuntimeError("LLM timeout"))
    simulate_mock = AsyncMock(side_effect=_mock_simulate_one_segment)

    with (
        patch("backend.services.segment_suggester.suggest_segments", suggest_mock),
        patch("backend.api.quickscan.load_personas", return_value=MOCK_PERSONAS),
        patch("backend.api.quickscan.simulate_one_segment", simulate_mock),
        patch("backend.services.quickscan_summariser.generate_quickscan", summariser_mock),
    ):
        with TestClient(app) as client:
            response = client.post(
                "/api/quickscan",
                json={"brief": "Test brief"},
            )

    events = parse_sse_text(response.text)
    error_events = events_of_type(events, "error")
    assert len(error_events) >= 1


def test_quickscan_default_category():
    """POST without 'category' key → uses default 'General', no 422."""
    suggest_mock = AsyncMock(return_value=MOCK_SEGMENTS_RESULT)
    summariser_mock = AsyncMock(return_value=MOCK_QUICKSCAN_RESULT)
    simulate_mock = AsyncMock(side_effect=_mock_simulate_one_segment)

    with (
        patch("backend.services.segment_suggester.suggest_segments", suggest_mock),
        patch("backend.api.quickscan.load_personas", return_value=MOCK_PERSONAS),
        patch("backend.api.quickscan.simulate_one_segment", simulate_mock),
        patch("backend.services.quickscan_summariser.generate_quickscan", summariser_mock),
    ):
        with TestClient(app) as client:
            response = client.post("/api/quickscan", json={"brief": "Test brief"})

    assert response.status_code == 200


def test_quickscan_segment_start_events():
    """A 'segment_start' event must appear for each of the 5 segments."""
    response = _run_quickscan_mocked()
    events = parse_sse_text(response.text)
    start_events = events_of_type(events, "segment_start")
    assert len(start_events) == 5


def test_quickscan_scores_in_range():
    """All 'response' events must have score in [10, 95]."""
    response = _run_quickscan_mocked()
    events = parse_sse_text(response.text)
    response_events = events_of_type(events, "response")
    for evt in response_events:
        score = evt.get("score", 50)
        assert 10 <= score <= 95, f"Score {score} out of expected range [10, 95]"
