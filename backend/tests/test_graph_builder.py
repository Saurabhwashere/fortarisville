"""
Tests for backend/services/graph_builder.py

Uses unittest.mock to patch out the LLM and Zep so no real network calls
are made.  All file I/O is redirected to a pytest tmp_path directory.
"""

import json
import os
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from backend.models.simulation import GraphResult
from backend.services.llm_client import LLMError


# ---------------------------------------------------------------------------
# Shared fixtures / helpers
# ---------------------------------------------------------------------------

VALID_LLM_RESPONSE = json.dumps(
    {
        "entities": [
            {"name": "City Council", "type": "Organisation", "description": "Local governing body"},
            {"name": "Residents", "type": "Group", "description": "People living in the area"},
        ],
        "relationships": [
            {"from": "City Council", "to": "Residents", "relationship": "governs"}
        ],
        "scenario_summary": (
            "The city council is considering a new zoning policy. "
            "Residents are divided over the proposed changes. "
            "Environmental groups oppose the plan."
        ),
        "simulation_axes": [
            "cost vs environment tradeoff",
            "short-term vs long-term thinking",
            "individual vs community interest",
        ],
    }
)

PROJECT_ID = "test-project-abc123"


# ---------------------------------------------------------------------------
# Test: GraphResult correctly populated from LLM response
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_graph_result_populated_from_llm_response(tmp_path):
    """GraphResult fields should match the mocked LLM output."""
    with patch(
        "backend.services.graph_builder.complete",
        new=AsyncMock(return_value=VALID_LLM_RESPONSE),
    ):
        from backend.services.graph_builder import build_graph

        result = await build_graph(
            seed_text="A city council proposes a new zoning law.",
            project_id=PROJECT_ID,
            data_dir=tmp_path,
        )

    assert isinstance(result, GraphResult)
    assert result.project_id == PROJECT_ID
    assert len(result.entities) == 2
    assert result.entities[0]["name"] == "City Council"
    assert len(result.relationships) == 1
    assert result.relationships[0]["from"] == "City Council"
    assert "city council" in result.scenario_summary.lower()
    assert len(result.simulation_axes) == 3
    assert result.simulation_axes[0] == "cost vs environment tradeoff"


# ---------------------------------------------------------------------------
# Test: graph.json written to correct path
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_graph_json_written_to_correct_path(tmp_path):
    """build_graph must write graph.json inside tmp_path/{project_id}/."""
    with patch(
        "backend.services.graph_builder.complete",
        new=AsyncMock(return_value=VALID_LLM_RESPONSE),
    ):
        from backend.services.graph_builder import build_graph

        await build_graph(
            seed_text="Urban planning scenario.",
            project_id=PROJECT_ID,
            data_dir=tmp_path,
        )

    graph_file = tmp_path / PROJECT_ID / "graph.json"
    assert graph_file.exists(), "graph.json was not created"

    saved = json.loads(graph_file.read_text(encoding="utf-8"))
    assert saved["project_id"] == PROJECT_ID
    assert "entities" in saved
    assert "relationships" in saved
    assert "scenario_summary" in saved
    assert "simulation_axes" in saved


# ---------------------------------------------------------------------------
# Test: invalid JSON from LLM raises LLMError
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_invalid_json_from_llm_raises_llm_error(tmp_path):
    """If llm_client.complete returns invalid JSON, LLMError must be raised."""
    # llm_client.complete itself raises LLMError on bad JSON when json_mode=True,
    # but we simulate the case where the string slips through (or we re-raise).
    bad_json = "This is not JSON at all."

    with patch(
        "backend.services.graph_builder.complete",
        new=AsyncMock(return_value=bad_json),
    ):
        from backend.services.graph_builder import build_graph

        with pytest.raises(LLMError):
            await build_graph(
                seed_text="Some scenario.",
                project_id=PROJECT_ID,
                data_dir=tmp_path,
            )


# ---------------------------------------------------------------------------
# Test: Zep failure is non-fatal (zep_graph_id=None, no exception)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_zep_failure_is_non_fatal(tmp_path, monkeypatch):
    """If Zep raises an exception, build_graph must log a warning and still return a result."""
    monkeypatch.setenv("ZEP_API_KEY", "fake-key-for-testing")

    import sys
    mock_zep_instance = MagicMock()
    mock_zep_instance.graph = MagicMock()
    mock_zep_instance.graph.add = AsyncMock(side_effect=RuntimeError("Network error"))

    fake_zep_module = MagicMock()
    fake_zep_client_module = MagicMock()
    fake_zep_client_module.AsyncZep = MagicMock(return_value=mock_zep_instance)
    sys.modules.setdefault("zep_cloud", fake_zep_module)
    sys.modules["zep_cloud.client"] = fake_zep_client_module

    import backend.services.graph_builder as gb_module

    with patch(
        "backend.services.graph_builder.complete",
        new=AsyncMock(return_value=VALID_LLM_RESPONSE),
    ):
        result = await gb_module.build_graph(
            seed_text="Scenario with Zep failure.",
            project_id=PROJECT_ID,
            data_dir=tmp_path,
        )

    # build_graph should complete without raising; graph.json should exist
    assert isinstance(result, GraphResult)
    assert (tmp_path / PROJECT_ID / "graph.json").exists()


# ---------------------------------------------------------------------------
# Test: zep_graph_id is None when ZEP_API_KEY is missing
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_zep_storage_skipped_when_no_api_key(tmp_path, monkeypatch):
    """When ZEP_API_KEY is absent, build_graph still returns a valid result."""
    monkeypatch.delenv("ZEP_API_KEY", raising=False)

    with patch(
        "backend.services.graph_builder.complete",
        new=AsyncMock(return_value=VALID_LLM_RESPONSE),
    ):
        from backend.services.graph_builder import build_graph

        result = await build_graph(
            seed_text="Scenario without Zep.",
            project_id=PROJECT_ID,
            data_dir=tmp_path,
        )

    assert isinstance(result, GraphResult)
    assert result.project_id == PROJECT_ID
    assert (tmp_path / PROJECT_ID / "graph.json").exists()


# ---------------------------------------------------------------------------
# Test: project directory is created if it doesn't exist
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_project_directory_created_if_missing(tmp_path):
    """build_graph should create the project directory tree automatically."""
    # Use a deeper nested path that definitely doesn't exist yet.
    nested_base = tmp_path / "deep" / "nested"

    with patch(
        "backend.services.graph_builder.complete",
        new=AsyncMock(return_value=VALID_LLM_RESPONSE),
    ):
        from backend.services.graph_builder import build_graph

        await build_graph(
            seed_text="Testing directory creation.",
            project_id="new-project-xyz",
            data_dir=nested_base,
        )

    assert (nested_base / "new-project-xyz" / "graph.json").exists()


# ---------------------------------------------------------------------------
# Test: DATA_PROJECTS_DIR env var overrides default path
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_data_projects_dir_env_var_overrides_default(tmp_path, monkeypatch):
    """Setting DATA_PROJECTS_DIR env var should redirect file I/O."""
    monkeypatch.setenv("DATA_PROJECTS_DIR", str(tmp_path))
    monkeypatch.delenv("ZEP_API_KEY", raising=False)

    with patch(
        "backend.services.graph_builder.complete",
        new=AsyncMock(return_value=VALID_LLM_RESPONSE),
    ):
        from backend.services import graph_builder as gb

        # Call without explicit data_dir so it uses the env var.
        result = await gb.build_graph(
            seed_text="Env var override test.",
            project_id="env-proj-001",
        )

    assert (tmp_path / "env-proj-001" / "graph.json").exists()
    assert result.project_id == "env-proj-001"
