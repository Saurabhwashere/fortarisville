"""
graph_builder.py — Builds a scenario knowledge graph from seed text.

Uses the LLM to extract entities, relationships, scenario summary, and
simulation axes from free-text seed input, then persists to disk and
optionally stores in Zep.
"""

import json
import logging
import os
from pathlib import Path

from backend.models.simulation import GraphResult
from backend.services.llm_client import complete, LLMError

logger = logging.getLogger(__name__)

# Default base directory for project data.  Can be overridden via the
# DATA_PROJECTS_DIR environment variable (useful in tests).
_DEFAULT_DATA_DIR = Path(__file__).parent.parent / "data" / "projects"


def _get_data_dir() -> Path:
    env_override = os.environ.get("DATA_PROJECTS_DIR")
    if env_override:
        return Path(env_override)
    return _DEFAULT_DATA_DIR


_SYSTEM_PROMPT = """\
You are a knowledge-graph extraction assistant. When given a scenario description,
you MUST return ONLY a single valid JSON object with no preamble, no markdown fences,
and no trailing commentary. The JSON object must have exactly these four keys:

- "entities": an array of objects, each with "name" (string), "type" (string), and
  "description" (string)
- "relationships": an array of objects, each with "from" (string), "to" (string),
  and "relationship" (string)
- "scenario_summary": a 2-3 sentence plain English summary of the scenario
- "simulation_axes": an array of 3-5 strings, each describing a dimension along which
  agents may differ (e.g. "cost vs environment tradeoff")

Return ONLY the JSON object. Do not include any other text."""


async def _store_to_zep(
    project_id: str,
    graph_result: GraphResult,
    project_dir: Path,
) -> None:
    """
    Store the extracted graph to Zep.

    Uses project_id as the Zep graph_id — one graph per project.
    Stores the full document as JSON so Zep can extract entities and
    relationships automatically via its own pipeline, then stores each
    entity individually as plain text for richer node retrieval.
    """
    from zep_cloud.client import AsyncZep  # type: ignore
    from zep_cloud.errors import BadRequestError  # type: ignore

    zep_client = AsyncZep(api_key=os.environ["ZEP_API_KEY"])

    # Create the graph in Zep (idempotent — ignore if it already exists)
    try:
        await zep_client.graph.create(graph_id=project_id)
    except BadRequestError:
        pass  # graph already exists

    # Store full structured graph as JSON
    await zep_client.graph.add(
        graph_id=project_id,
        type="json",
        data=json.dumps(
            {
                "scenario_summary": graph_result.scenario_summary,
                "simulation_axes": graph_result.simulation_axes,
                "entities": graph_result.entities,
                "relationships": graph_result.relationships,
            }
        ),
    )

    # Store each entity as plain text so Zep indexes them as named nodes
    for entity in graph_result.entities:
        name = entity.get("name", "")
        etype = entity.get("type", "entity")
        description = entity.get("description", "")
        await zep_client.graph.add(
            graph_id=project_id,
            type="text",
            data=f"{name} is a {etype}. {description}",
        )

    # Write metadata so we can confirm Zep storage occurred
    metadata_path = project_dir / "graph_metadata.json"
    metadata_path.write_text(
        json.dumps({"zep_graph_id": project_id}),
        encoding="utf-8",
    )


async def build_graph(
    seed_text: str,
    project_id: str,
    data_dir: Path | None = None,
) -> GraphResult:
    """Build a scenario knowledge graph from *seed_text*.

    Args:
        seed_text: Free-text description of the scenario to analyse.
        project_id: Unique identifier for the owning project.
        data_dir: Override for the base projects data directory (used in tests).
                  If None, falls back to the DATA_PROJECTS_DIR env var, then the
                  default ``backend/data/projects`` path.

    Returns:
        A fully populated :class:`GraphResult`.

    Raises:
        LLMError: If the LLM returns invalid JSON or the API call fails.
    """
    agent_model = os.environ.get("AGENT_MODEL", "gpt-4o")

    # ------------------------------------------------------------------
    # 1. Call the LLM to extract graph data
    # ------------------------------------------------------------------
    raw_json_str = await complete(
        system=_SYSTEM_PROMPT,
        user=seed_text,
        model=agent_model,
        json_mode=True,
    )

    try:
        data = json.loads(raw_json_str)
    except json.JSONDecodeError as exc:
        raise LLMError(f"Graph builder received invalid JSON from LLM: {exc}") from exc

    entities: list[dict] = data.get("entities", [])
    relationships: list[dict] = data.get("relationships", [])
    scenario_summary: str = data.get("scenario_summary", "")
    simulation_axes: list[str] = data.get("simulation_axes", [])

    # ------------------------------------------------------------------
    # 2. Build the GraphResult
    # ------------------------------------------------------------------
    result = GraphResult(
        project_id=project_id,
        entities=entities,
        relationships=relationships,
        scenario_summary=scenario_summary,
        simulation_axes=simulation_axes,
        zep_graph_id=project_id,  # always set; Zep storage attempted below
    )

    # ------------------------------------------------------------------
    # 3. Persist to disk (authoritative fallback)
    # ------------------------------------------------------------------
    base = data_dir if data_dir is not None else _get_data_dir()
    project_dir = base / project_id
    project_dir.mkdir(parents=True, exist_ok=True)

    graph_path = project_dir / "graph.json"
    graph_path.write_text(
        json.dumps(result.model_dump(), indent=2, default=str),
        encoding="utf-8",
    )
    logger.info("Graph saved to %s", graph_path)

    # ------------------------------------------------------------------
    # 4. Store to Zep (non-fatal — graph.json is the fallback)
    # ------------------------------------------------------------------
    try:
        await _store_to_zep(project_id, result, project_dir)
        logger.info("Graph stored to Zep for project %s", project_id)
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Zep storage failed for %s: %s. Continuing with file-based fallback.",
            project_id,
            exc,
        )

    return result


async def get_scenario_context(project_id: str, query: str) -> str:
    """
    Search the Zep knowledge graph for context relevant to *query*.

    Returns a formatted string of matching edges/facts, or an empty string
    if Zep is not configured or the search returns no results.

    Args:
        project_id: The project whose Zep knowledge graph to search.
        query:      Natural-language query for semantic edge search.

    Returns:
        A newline-separated string of relevant facts, or "".
    """
    zep_api_key = os.environ.get("ZEP_API_KEY")
    if not zep_api_key:
        logger.warning(
            "ZEP_API_KEY not set — get_scenario_context returning empty for project %s",
            project_id,
        )
        return ""

    try:
        from zep_cloud.client import AsyncZep  # type: ignore

        zep = AsyncZep(api_key=zep_api_key)
        results = await zep.graph.search(
            graph_id=project_id,
            query=query,
            scope="edges",
        )

        # graph.search() returns a GraphSearchResults object with .edges / .nodes / .episodes
        edges = getattr(results, "edges", None) or []
        if not edges:
            return ""

        lines: list[str] = []
        for edge in edges:
            fact = getattr(edge, "fact", None)
            if fact:
                lines.append(str(fact))

        return "\n".join(lines)

    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Zep context search failed for project %s — returning empty. Error: %s",
            project_id,
            exc,
        )
        return ""
