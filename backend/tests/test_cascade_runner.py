"""
test_cascade_runner.py — Unit tests for cascade_runner.run_cascade() async generator.

Mocks survey_runner.run_survey to avoid real LLM/simulation calls.
Verifies SSE event structure, sequencing, and net_shifts calculation.
"""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from backend.services.cascade_runner import run_cascade

# ---------------------------------------------------------------------------
# Helpers & fixtures
# ---------------------------------------------------------------------------

COMMUNITIES = [
    "Leading Lifestyles",
    "Metrotechs",
    "Aspirationals",
    "Hearth and Home",
    "Doing Fine",
    "Fair Go",
]


def _make_mock_result(mean: float = 3.0):
    """Create a MagicMock SimulationResult with given mean for all communities."""
    result = MagicMock()
    result.community_scores = {
        community: {
            "mean": mean,
            "pct_positive": 50.0,
            "pct_negative": 10.0,
            "count": 10,
        }
        for community in COMMUNITIES
    }
    return result


async def _collect(generator) -> list[dict]:
    """Consume an async generator of SSE strings and return parsed event dicts."""
    events: list[dict] = []
    async for line in generator:
        line = line.strip()
        if not line.startswith("data: "):
            continue
        payload = line[6:].strip()
        if not payload:
            continue
        try:
            events.append(json.loads(payload))
        except json.JSONDecodeError:
            pass
    return events


def _make_survey_mock(*means: float):
    """Build an AsyncMock that returns successive SimulationResults with given means."""
    side_effects = [_make_mock_result(m) for m in means]
    return AsyncMock(side_effect=side_effects)


SAMPLE_TWO_PHASES = [
    {"label": "Baseline", "event_description": ""},
    {"label": "After media coverage", "event_description": "3 months of negative press"},
]

SAMPLE_THREE_PHASES = [
    {"label": "Baseline", "event_description": ""},
    {"label": "After media", "event_description": "Sustained negative media"},
    {"label": "After opposition", "event_description": "Opposition campaign launched"},
]


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


async def test_phase_start_event_for_each_phase():
    """2 phases → exactly 2 'phase_start' events."""
    mock_survey = _make_survey_mock(3.0, 2.5)
    with patch("backend.services.cascade_runner.survey_runner.run_survey", mock_survey):
        events = await _collect(run_cascade(
            base_scenario="Carbon tax",
            phases=SAMPLE_TWO_PHASES,
            project_id="test-proj",
        ))
    phase_starts = [e for e in events if e.get("event") == "phase_start"]
    assert len(phase_starts) == 2


async def test_phase_start_has_correct_num():
    """First 'phase_start' event must have phase_num == 1."""
    mock_survey = _make_survey_mock(3.0, 2.5)
    with patch("backend.services.cascade_runner.survey_runner.run_survey", mock_survey):
        events = await _collect(run_cascade(
            base_scenario="Carbon tax",
            phases=SAMPLE_TWO_PHASES,
            project_id="test-proj",
        ))
    first_start = next(e for e in events if e.get("event") == "phase_start")
    assert first_start["phase_num"] == 1


async def test_phase_complete_event_for_each_phase():
    """2 phases → exactly 2 'phase_complete' events."""
    mock_survey = _make_survey_mock(3.0, 2.5)
    with patch("backend.services.cascade_runner.survey_runner.run_survey", mock_survey):
        events = await _collect(run_cascade(
            base_scenario="Carbon tax",
            phases=SAMPLE_TWO_PHASES,
            project_id="test-proj",
        ))
    phase_completes = [e for e in events if e.get("event") == "phase_complete"]
    assert len(phase_completes) == 2


async def test_phase_complete_has_community_scores():
    """Each 'phase_complete' event must have community_scores with all 6 communities."""
    mock_survey = _make_survey_mock(3.0, 2.5)
    with patch("backend.services.cascade_runner.survey_runner.run_survey", mock_survey):
        events = await _collect(run_cascade(
            base_scenario="Carbon tax",
            phases=SAMPLE_TWO_PHASES,
            project_id="test-proj",
        ))
    phase_completes = [e for e in events if e.get("event") == "phase_complete"]
    for evt in phase_completes:
        scores = evt.get("community_scores", {})
        assert len(scores) == 6, f"Expected 6 communities, got {len(scores)}"


async def test_cascade_complete_event_present():
    """Exactly 1 'cascade_complete' event must be emitted."""
    mock_survey = _make_survey_mock(3.0, 2.5)
    with patch("backend.services.cascade_runner.survey_runner.run_survey", mock_survey):
        events = await _collect(run_cascade(
            base_scenario="Carbon tax",
            phases=SAMPLE_TWO_PHASES,
            project_id="test-proj",
        ))
    cascade_completes = [e for e in events if e.get("event") == "cascade_complete"]
    assert len(cascade_completes) == 1


async def test_cascade_complete_phases_array_length():
    """cascade_complete.phases array length must equal number of input phases."""
    mock_survey = _make_survey_mock(3.0, 2.5)
    with patch("backend.services.cascade_runner.survey_runner.run_survey", mock_survey):
        events = await _collect(run_cascade(
            base_scenario="Carbon tax",
            phases=SAMPLE_TWO_PHASES,
            project_id="test-proj",
        ))
    complete_evt = next(e for e in events if e.get("event") == "cascade_complete")
    assert len(complete_evt["phases"]) == 2


async def test_net_shifts_calculated():
    """Phase 1 mean=3.0, Phase 2 mean=2.5 → net_shift for each community == -0.5."""
    mock_survey = _make_survey_mock(3.0, 2.5)
    with patch("backend.services.cascade_runner.survey_runner.run_survey", mock_survey):
        events = await _collect(run_cascade(
            base_scenario="Carbon tax",
            phases=SAMPLE_TWO_PHASES,
            project_id="test-proj",
        ))
    complete_evt = next(e for e in events if e.get("event") == "cascade_complete")
    net_shifts = complete_evt.get("net_shifts", {})
    assert "Leading Lifestyles" in net_shifts
    assert abs(net_shifts["Leading Lifestyles"] - (-0.5)) < 0.001


async def test_net_shifts_empty_on_single_phase():
    """Single phase → cascade_complete.net_shifts must be empty {}."""
    mock_survey = _make_survey_mock(3.0)
    single_phase = [{"label": "Baseline", "event_description": ""}]
    with patch("backend.services.cascade_runner.survey_runner.run_survey", mock_survey):
        events = await _collect(run_cascade(
            base_scenario="Carbon tax",
            phases=single_phase,
            project_id="test-proj",
        ))
    complete_evt = next(e for e in events if e.get("event") == "cascade_complete")
    assert complete_evt.get("net_shifts") == {}


async def test_done_event_last():
    """The very last event must be the done sentinel {"done": true}."""
    mock_survey = _make_survey_mock(3.0, 2.5)
    with patch("backend.services.cascade_runner.survey_runner.run_survey", mock_survey):
        events = await _collect(run_cascade(
            base_scenario="Carbon tax",
            phases=SAMPLE_TWO_PHASES,
            project_id="test-proj",
        ))
    assert events[-1].get("done") is True


async def test_empty_phases_emits_error():
    """phases=[] → 'error' event emitted, followed by done."""
    events = await _collect(run_cascade(
        base_scenario="Carbon tax",
        phases=[],
        project_id="test-proj",
    ))
    error_events = [e for e in events if e.get("event") == "error"]
    assert len(error_events) >= 1
    assert events[-1].get("done") is True


async def test_phase_2_context_injected():
    """Phase 2's scenario_override must contain 'PRIOR COMMUNITY REACTIONS' from phase 1."""
    captured_overrides: list[str] = []

    async def capture_override(**kwargs):
        override = kwargs.get("scenario_summary_override", "")
        captured_overrides.append(override)
        return _make_mock_result(3.0)

    with patch("backend.services.cascade_runner.survey_runner.run_survey", capture_override):
        await _collect(run_cascade(
            base_scenario="Carbon tax",
            phases=SAMPLE_TWO_PHASES,
            project_id="test-proj",
        ))

    assert len(captured_overrides) == 2
    # Phase 2 override should reference prior community reactions
    phase_2_override = captured_overrides[1]
    assert "PRIOR COMMUNITY REACTIONS" in phase_2_override or "Prior" in phase_2_override


async def test_phase_1_uses_raw_scenario():
    """Phase 1's scenario_override must equal the raw base_scenario string."""
    captured_overrides: list[str] = []

    async def capture_override(**kwargs):
        captured_overrides.append(kwargs.get("scenario_summary_override", ""))
        return _make_mock_result(3.0)

    base_scenario = "Original scenario text"
    with patch("backend.services.cascade_runner.survey_runner.run_survey", capture_override):
        await _collect(run_cascade(
            base_scenario=base_scenario,
            phases=SAMPLE_TWO_PHASES,
            project_id="test-proj",
        ))

    assert captured_overrides[0] == base_scenario


async def test_survey_failure_emits_error():
    """If survey_runner.run_survey raises, an 'error' event must be emitted."""
    mock_survey = AsyncMock(side_effect=RuntimeError("Survey failed"))
    with patch("backend.services.cascade_runner.survey_runner.run_survey", mock_survey):
        events = await _collect(run_cascade(
            base_scenario="Carbon tax",
            phases=SAMPLE_TWO_PHASES,
            project_id="test-proj",
        ))
    error_events = [e for e in events if e.get("event") == "error"]
    assert len(error_events) >= 1


async def test_three_phases_all_complete():
    """3 phases → 3 phase_start, 3 phase_complete, 1 cascade_complete."""
    mock_survey = _make_survey_mock(3.0, 2.5, 2.0)
    with patch("backend.services.cascade_runner.survey_runner.run_survey", mock_survey):
        events = await _collect(run_cascade(
            base_scenario="Carbon tax",
            phases=SAMPLE_THREE_PHASES,
            project_id="test-proj",
        ))
    assert len([e for e in events if e.get("event") == "phase_start"]) == 3
    assert len([e for e in events if e.get("event") == "phase_complete"]) == 3
    assert len([e for e in events if e.get("event") == "cascade_complete"]) == 1


async def test_phase_complete_community_scores_rounded():
    """community_scores in phase_complete must have mean values rounded to ≤ 3 decimal places."""
    mock_survey = _make_survey_mock(3.123456789)
    single_phase = [{"label": "Baseline", "event_description": ""}]
    with patch("backend.services.cascade_runner.survey_runner.run_survey", mock_survey):
        events = await _collect(run_cascade(
            base_scenario="Carbon tax",
            phases=single_phase,
            project_id="test-proj",
        ))
    phase_complete = next(e for e in events if e.get("event") == "phase_complete")
    for community, scores in phase_complete["community_scores"].items():
        mean_str = str(scores["mean"])
        if "." in mean_str:
            decimal_places = len(mean_str.split(".")[1])
            assert decimal_places <= 3, f"Too many decimal places in mean: {scores['mean']}"


async def test_cascade_complete_net_shifts_positive():
    """Phase 2 mean > phase 1 → net_shift is positive."""
    mock_survey = _make_survey_mock(2.5, 3.5)  # sentiment improved
    with patch("backend.services.cascade_runner.survey_runner.run_survey", mock_survey):
        events = await _collect(run_cascade(
            base_scenario="Carbon tax",
            phases=SAMPLE_TWO_PHASES,
            project_id="test-proj",
        ))
    complete_evt = next(e for e in events if e.get("event") == "cascade_complete")
    for community, shift in complete_evt["net_shifts"].items():
        assert shift > 0, f"Expected positive shift for {community}, got {shift}"
