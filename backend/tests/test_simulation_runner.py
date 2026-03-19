"""
Tests for backend/services/simulation_runner.py.

Mocks:
  - llm_client.complete      → returns short fake responses
  - helix_sampler.weighted_sample → returns 3 fake Persona objects

Verifies:
  - status_callback is called once per round
  - round JSON files are written for each round
  - SimulationResult has the correct structure
  - raw_responses accumulates entries from all rounds

Uses tmp_path for the data directory and @pytest.mark.asyncio for async tests.
"""

import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from backend.models.persona import Demographics, Persona, Psychographics
from backend.models.simulation import SimulationConfig, SimulationResult, SimulationStatus
from backend.services import simulation_runner


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_fake_persona(idx: int) -> Persona:
    """Return a minimal Persona that profile_generator can handle."""
    return Persona(
        id=str(100 + idx),
        name=f"TestPersona{idx}",
        demographics=Demographics(location="Sydney"),
        psychographics=Psychographics(values=["Test"]),
        backstory=f"You are test persona {idx}. Respond concisely.",
        extra={
            "community": ["Alpha Community", "Beta Community", "Gamma Community"][idx % 3],
            "population_pct": 33.3,
            "raw_psychographics": {
                "progressiveness": "more_progressive",
                "spending_level": "Mid Market",
            },
        },
    )


FAKE_PERSONAS = [_make_fake_persona(i) for i in range(3)]

FAKE_GRAPH_DATA = {
    "project_id": "test-project",
    "entities": [],
    "relationships": [],
    "scenario_summary": "A test scenario about infrastructure funding.",
    "simulation_axes": ["support", "opposition"],
    "zep_graph_id": None,
}


@pytest.fixture()
def project_dir(tmp_path: Path) -> Path:
    """Create a fake project directory with a graph.json inside tmp_path."""
    proj_dir = tmp_path / "test-project"
    proj_dir.mkdir(parents=True)
    graph_file = proj_dir / "graph.json"
    graph_file.write_text(json.dumps(FAKE_GRAPH_DATA), encoding="utf-8")
    return tmp_path  # return the projects base dir


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_config(rounds: int = 2, population_size: int = 3) -> SimulationConfig:
    return SimulationConfig(
        population_size=population_size,
        rounds=rounds,
        seed_text="test seed",
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_status_callback_called_once_per_round(project_dir: Path):
    """status_callback must be invoked exactly once for each round."""
    config = _make_config(rounds=3)
    callback_calls: list[SimulationStatus] = []

    async def fake_callback(status: SimulationStatus) -> None:
        callback_calls.append(status)

    with (
        patch(
            "backend.services.simulation_runner.helix_sampler.weighted_sample",
            return_value=FAKE_PERSONAS,
        ),
        patch(
            "backend.services.llm_client.complete",
            new_callable=AsyncMock,
            return_value="This is a fake agent response.",
        ),
        patch.dict(
            "os.environ",
            {"DATA_PROJECTS_DIR": str(project_dir), "AGENT_MODEL": "gpt-4o-mini"},
        ),
    ):
        result = await simulation_runner.run_simulation(
            config=config,
            project_id="test-project",
            simulation_id="sim-001",
            status_callback=fake_callback,
        )

    assert len(callback_calls) == config.rounds, (
        f"Expected {config.rounds} callback calls, got {len(callback_calls)}"
    )


@pytest.mark.asyncio
async def test_round_json_files_are_written(project_dir: Path):
    """A JSON file must be created for each round in the project directory."""
    config = _make_config(rounds=2)
    simulation_id = "sim-002"

    async def noop_callback(status: SimulationStatus) -> None:
        pass

    with (
        patch(
            "backend.services.simulation_runner.helix_sampler.weighted_sample",
            return_value=FAKE_PERSONAS,
        ),
        patch(
            "backend.services.llm_client.complete",
            new_callable=AsyncMock,
            return_value="Fake response.",
        ),
        patch.dict(
            "os.environ",
            {"DATA_PROJECTS_DIR": str(project_dir), "AGENT_MODEL": "gpt-4o-mini"},
        ),
    ):
        await simulation_runner.run_simulation(
            config=config,
            project_id="test-project",
            simulation_id=simulation_id,
            status_callback=noop_callback,
        )

    proj_dir = project_dir / "test-project"
    for round_num in range(1, config.rounds + 1):
        round_file = proj_dir / f"{simulation_id}_round_{round_num}.json"
        assert round_file.exists(), f"Round file missing: {round_file}"
        data = json.loads(round_file.read_text())
        assert data["round"] == round_num
        assert "world_state" in data
        assert "responses" in data


@pytest.mark.asyncio
async def test_simulation_result_structure(project_dir: Path):
    """SimulationResult must have the correct fields and types."""
    config = _make_config(rounds=2)
    simulation_id = "sim-003"
    statuses_received: list[SimulationStatus] = []

    async def capture_callback(status: SimulationStatus) -> None:
        statuses_received.append(status)

    with (
        patch(
            "backend.services.simulation_runner.helix_sampler.weighted_sample",
            return_value=FAKE_PERSONAS,
        ),
        patch(
            "backend.services.llm_client.complete",
            new_callable=AsyncMock,
            return_value="Fake response text.",
        ),
        patch.dict(
            "os.environ",
            {"DATA_PROJECTS_DIR": str(project_dir), "AGENT_MODEL": "gpt-4o-mini"},
        ),
    ):
        result = await simulation_runner.run_simulation(
            config=config,
            project_id="test-project",
            simulation_id=simulation_id,
            status_callback=capture_callback,
        )

    assert isinstance(result, SimulationResult)
    assert result.simulation_id == simulation_id

    # rounds list has one entry per round
    assert len(result.rounds) == config.rounds
    for i, round_data in enumerate(result.rounds, start=1):
        assert round_data["round"] == i
        assert "world_state" in round_data

    # community_breakdown is a non-empty dict
    assert isinstance(result.community_breakdown, dict)
    assert len(result.community_breakdown) > 0

    # raw_responses has entries for every agent in every round
    expected_raw = config.population_size * config.rounds
    assert len(result.raw_responses) == expected_raw, (
        f"Expected {expected_raw} raw responses, got {len(result.raw_responses)}"
    )


@pytest.mark.asyncio
async def test_result_json_is_written(project_dir: Path):
    """The _result.json file must be written after a completed simulation."""
    config = _make_config(rounds=1)
    simulation_id = "sim-004"

    async def noop_callback(status: SimulationStatus) -> None:
        pass

    with (
        patch(
            "backend.services.simulation_runner.helix_sampler.weighted_sample",
            return_value=FAKE_PERSONAS,
        ),
        patch(
            "backend.services.llm_client.complete",
            new_callable=AsyncMock,
            return_value="Fake.",
        ),
        patch.dict(
            "os.environ",
            {"DATA_PROJECTS_DIR": str(project_dir), "AGENT_MODEL": "gpt-4o-mini"},
        ),
    ):
        await simulation_runner.run_simulation(
            config=config,
            project_id="test-project",
            simulation_id=simulation_id,
            status_callback=noop_callback,
        )

    result_file = project_dir / "test-project" / f"{simulation_id}_result.json"
    assert result_file.exists(), "result.json not written"
    data = json.loads(result_file.read_text())
    assert data["simulation_id"] == simulation_id
    assert "rounds" in data
    assert "community_breakdown" in data
    assert "raw_responses" in data


@pytest.mark.asyncio
async def test_status_callback_final_status_is_complete(project_dir: Path):
    """The last status_callback call must have status='complete'."""
    config = _make_config(rounds=2)
    simulation_id = "sim-005"
    statuses: list[SimulationStatus] = []

    async def capture(status: SimulationStatus) -> None:
        statuses.append(status)

    with (
        patch(
            "backend.services.simulation_runner.helix_sampler.weighted_sample",
            return_value=FAKE_PERSONAS,
        ),
        patch(
            "backend.services.llm_client.complete",
            new_callable=AsyncMock,
            return_value="Response.",
        ),
        patch.dict(
            "os.environ",
            {"DATA_PROJECTS_DIR": str(project_dir), "AGENT_MODEL": "gpt-4o-mini"},
        ),
    ):
        await simulation_runner.run_simulation(
            config=config,
            project_id="test-project",
            simulation_id=simulation_id,
            status_callback=capture,
        )

    assert statuses[-1].status == "complete"
    assert statuses[-1].simulation_id == simulation_id
