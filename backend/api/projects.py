"""
projects.py — FastAPI router for /api/projects endpoints.

Provides full CRUD-like operations for Fortaris simulation projects:
  POST   /api/projects          — create a project and build its knowledge graph
  GET    /api/projects          — list all projects
  GET    /api/projects/{id}     — retrieve a single project with its graph
  DELETE /api/projects/{id}     — delete a project (stub, 204)
"""

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import List
from uuid import uuid4

from fastapi import APIRouter, HTTPException

from backend.models.simulation import GraphResult, Project, ProjectCreate
from backend.services.graph_builder import build_graph
from backend.services.zep_entity_reader import read_graph_for_visualisation

logger = logging.getLogger(__name__)

router = APIRouter()

# Base directory for persisted project data.
# Overridable via DATA_PROJECTS_DIR env var (used in tests).
def _projects_dir() -> Path:
    env_override = os.environ.get("DATA_PROJECTS_DIR")
    if env_override:
        return Path(env_override)
    return Path(__file__).parent.parent / "data" / "projects"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _load_project(project_id: str) -> Project:
    """Load a Project from disk, or raise 404."""
    project_dir = _projects_dir() / project_id
    project_file = project_dir / "project.json"
    graph_file = project_dir / "graph.json"

    if not project_file.exists():
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")

    project_data = json.loads(project_file.read_text(encoding="utf-8"))
    project = Project(**project_data)

    if graph_file.exists():
        graph_data = json.loads(graph_file.read_text(encoding="utf-8"))
        project.graph = GraphResult(**graph_data)

    return project


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/", response_model=Project, status_code=201)
async def create_project(payload: ProjectCreate) -> Project:
    """Create a new project, build its knowledge graph, and persist to disk."""
    project_id = str(uuid4())
    project_dir = _projects_dir() / project_id
    project_dir.mkdir(parents=True, exist_ok=True)

    # Build the knowledge graph (may raise LLMError on LLM failures).
    graph_result = await build_graph(
        seed_text=payload.seed_text,
        project_id=project_id,
        data_dir=_projects_dir(),
    )

    now = datetime.now(timezone.utc).isoformat()
    project_meta = {
        "id": project_id,
        "name": payload.name,
        "status": "graph_ready",
        "created_at": now,
        "graph_id": graph_result.zep_graph_id,
        "graph": graph_result.model_dump(),
        "population_size": payload.population_size,
        "rounds": payload.rounds,
    }

    project_file = project_dir / "project.json"
    project_file.write_text(
        json.dumps(project_meta, indent=2, default=str),
        encoding="utf-8",
    )
    logger.info("Project %s created and saved to %s", project_id, project_file)

    project = Project(
        id=project_id,
        name=payload.name,
        status="graph_ready",
        created_at=datetime.fromisoformat(now),
        graph_id=graph_result.zep_graph_id,
        graph=graph_result,
        population_size=payload.population_size,
        rounds=payload.rounds,
    )
    return project


@router.get("/", response_model=List[Project])
async def list_projects() -> List[Project]:
    """List all projects by scanning the projects data directory."""
    base = _projects_dir()
    if not base.exists():
        return []

    projects: List[Project] = []
    for entry in sorted(base.iterdir()):
        if not entry.is_dir():
            continue
        project_file = entry / "project.json"
        if not project_file.exists():
            continue
        try:
            project_data = json.loads(project_file.read_text(encoding="utf-8"))
            project = Project(**project_data)

            graph_file = entry / "graph.json"
            if graph_file.exists():
                graph_data = json.loads(graph_file.read_text(encoding="utf-8"))
                project.graph = GraphResult(**graph_data)

            projects.append(project)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to load project from %s: %s", entry, exc)

    return projects


@router.get("/{project_id}", response_model=Project)
async def get_project(project_id: str) -> Project:
    """Get a single project by ID, including its embedded graph."""
    return _load_project(project_id)


@router.get("/{project_id}/graph-data")
async def get_graph_data(project_id: str):
    """
    Returns graph data in vis-network format.
    Reads from Zep as the authoritative source.
    Falls back to graph.json if Zep is unavailable.
    """
    project_dir = _projects_dir() / project_id
    if not project_dir.exists():
        raise HTTPException(
            status_code=404, detail=f"Project {project_id} not found"
        )
    return await read_graph_for_visualisation(project_id)


@router.delete("/{project_id}", status_code=204)
async def delete_project(project_id: str):
    """Delete a project by ID. (Placeholder — returns 204)"""
    project_dir = _projects_dir() / project_id
    if not project_dir.exists():
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")
    # Full deletion left for a future implementation; for now just 204.
    return None
