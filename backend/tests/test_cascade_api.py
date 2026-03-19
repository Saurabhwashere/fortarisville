"""
test_cascade_api.py — SSE integration tests for POST /api/cascade.

Mocks survey_runner.run_survey at the cascade_runner level to avoid
real simulation. TestClient synchronously consumes the full SSE stream.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.tests.helpers import events_of_type, first_event, parse_sse_text

COMMUNITIES = [
    "Leading Lifestyles",
    "Metrotechs",
    "Aspirationals",
    "Hearth and Home",
    "Doing Fine",
    "Fair Go",
]


def _make_mock_result(mean: float = 3.0):
    result = MagicMock()
    result.community_scores = {
        c: {"mean": mean, "pct_positive": 50.0, "pct_negative": 10.0, "count": 10}
        for c in COMMUNITIES
    }
    return result


ONE_PHASE_BODY = {
    "base_scenario": "Carbon tax proposal for Australian businesses.",
    "phases": [{"label": "Baseline", "event_description": ""}],
    "project_id": "test-cascade-proj",
}

TWO_PHASE_BODY = {
    "base_scenario": "Carbon tax proposal for Australian businesses.",
    "phases": [
        {"label": "Baseline", "event_description": ""},
        {"label": "After media", "event_description": "3 months of negative media coverage"},
    ],
    "project_id": "test-cascade-proj",
}


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


# ---------------------------------------------------------------------------
# Validation tests
# ---------------------------------------------------------------------------


def test_cascade_missing_base_scenario_422(client):
    """POST {} → 422 (base_scenario required)."""
    response = client.post("/api/cascade", json={})
    assert response.status_code == 422


def test_cascade_empty_phases_emits_error(client):
    """POST with empty phases list → SSE error event (empty phases are handled gracefully)."""
    body = {
        "base_scenario": "Test scenario",
        "phases": [],
        "project_id": "test",
    }
    mock_survey = AsyncMock(return_value=_make_mock_result(3.0))
    with patch("backend.services.cascade_runner.survey_runner.run_survey", mock_survey):
        response = client.post("/api/cascade", json=body)
    assert response.status_code == 200
    events = parse_sse_text(response.text)
    error_events = events_of_type(events, "error")
    assert len(error_events) >= 1


# ---------------------------------------------------------------------------
# Happy path tests
# ---------------------------------------------------------------------------


def test_cascade_single_phase_happy_path(client):
    """1 phase → cascade_complete with total_phases == 1."""
    mock_survey = AsyncMock(return_value=_make_mock_result(3.0))
    with patch("backend.services.cascade_runner.survey_runner.run_survey", mock_survey):
        response = client.post("/api/cascade", json=ONE_PHASE_BODY)
    assert response.status_code == 200
    events = parse_sse_text(response.text)
    complete_evt = first_event(events, "cascade_complete")
    assert complete_evt is not None
    assert complete_evt["total_phases"] == 1


def test_cascade_two_phases_happy_path(client):
    """2 phases → stream contains 2× phase_start, 2× phase_complete, cascade_complete, done."""
    mock_survey = AsyncMock(side_effect=[_make_mock_result(3.0), _make_mock_result(2.5)])
    with patch("backend.services.cascade_runner.survey_runner.run_survey", mock_survey):
        response = client.post("/api/cascade", json=TWO_PHASE_BODY)
    assert response.status_code == 200
    events = parse_sse_text(response.text)

    assert len(events_of_type(events, "phase_start")) == 2
    assert len(events_of_type(events, "phase_complete")) == 2
    assert len(events_of_type(events, "cascade_complete")) == 1
    assert events[-1].get("done") is True


def test_cascade_phase_labels_preserved(client):
    """Phase labels in phase_start events must match request labels."""
    mock_survey = AsyncMock(side_effect=[_make_mock_result(3.0), _make_mock_result(2.5)])
    with patch("backend.services.cascade_runner.survey_runner.run_survey", mock_survey):
        response = client.post("/api/cascade", json=TWO_PHASE_BODY)
    events = parse_sse_text(response.text)
    start_events = events_of_type(events, "phase_start")
    labels = [e["phase_label"] for e in start_events]
    assert "Baseline" in labels
    assert "After media" in labels


def test_cascade_stream_ends_with_done(client):
    """Last event in the stream must be the done sentinel."""
    mock_survey = AsyncMock(return_value=_make_mock_result(3.0))
    with patch("backend.services.cascade_runner.survey_runner.run_survey", mock_survey):
        response = client.post("/api/cascade", json=ONE_PHASE_BODY)
    events = parse_sse_text(response.text)
    assert events[-1].get("done") is True


def test_cascade_default_project_id(client):
    """POST without project_id → uses default, no 422."""
    body = {
        "base_scenario": "Test scenario",
        "phases": [{"label": "Baseline", "event_description": ""}],
    }
    mock_survey = AsyncMock(return_value=_make_mock_result(3.0))
    with patch("backend.services.cascade_runner.survey_runner.run_survey", mock_survey):
        response = client.post("/api/cascade", json=body)
    assert response.status_code == 200


def test_cascade_phase_event_description_in_start(client):
    """Event descriptions from request phases appear in phase_start events."""
    mock_survey = AsyncMock(side_effect=[_make_mock_result(3.0), _make_mock_result(2.5)])
    with patch("backend.services.cascade_runner.survey_runner.run_survey", mock_survey):
        response = client.post("/api/cascade", json=TWO_PHASE_BODY)
    events = parse_sse_text(response.text)
    start_events = events_of_type(events, "phase_start")
    # Phase 2 should have the event_description
    phase_2_start = next((e for e in start_events if e.get("phase_num") == 2), None)
    assert phase_2_start is not None
    assert phase_2_start.get("event_description") == "3 months of negative media coverage"


def test_cascade_net_shifts_in_cascade_complete(client):
    """cascade_complete event must include net_shifts field."""
    mock_survey = AsyncMock(side_effect=[_make_mock_result(3.0), _make_mock_result(2.5)])
    with patch("backend.services.cascade_runner.survey_runner.run_survey", mock_survey):
        response = client.post("/api/cascade", json=TWO_PHASE_BODY)
    events = parse_sse_text(response.text)
    complete_evt = first_event(events, "cascade_complete")
    assert complete_evt is not None
    assert "net_shifts" in complete_evt
