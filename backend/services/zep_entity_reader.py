"""
zep_entity_reader.py — Read graph data from Zep for frontend visualisation.

Primary source: live Zep graph via graph.node.get_by_graph_id +
               graph.edge.get_by_graph_id
Fallback:       graph.json (static snapshot written at project creation)

Entity types are enriched from graph.json when Zep labels contain only
the generic "Entity" label (which is common for nodes extracted from free text).
"""

import json
import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)

try:
    from zep_cloud.client import AsyncZep  # type: ignore
    _ZEP_AVAILABLE = True
except ModuleNotFoundError:
    AsyncZep = None  # type: ignore
    _ZEP_AVAILABLE = False
    logger.warning("zep_cloud not installed — graph visualisation will use file fallback only.")

_zep_client = None


def get_zep_client():
    global _zep_client
    if not _ZEP_AVAILABLE:
        raise RuntimeError("zep_cloud is not installed in this environment.")
    if _zep_client is None:
        _zep_client = AsyncZep(api_key=os.environ["ZEP_API_KEY"])
    return _zep_client


async def read_graph_for_visualisation(project_id: str) -> dict:
    """
    Read the project knowledge graph for frontend visualisation.
    Fetches live data from Zep and enriches entity types from graph.json.
    Falls back to graph.json entirely if Zep is unavailable or empty.
    """
    try:
        client = get_zep_client()

        zep_nodes = await _fetch_all(client.graph.node.get_by_graph_id, project_id)
        if not zep_nodes:
            logger.info("Zep returned no nodes for %s, using file fallback", project_id)
            return _file_fallback(project_id)

        zep_edges = await _fetch_all(client.graph.edge.get_by_graph_id, project_id)
        return _transform_zep_to_vis(project_id, zep_nodes, zep_edges)

    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Zep graph fetch failed for %s (%s) — using file fallback", project_id, exc
        )
        return _file_fallback(project_id)


# ── Zep pagination helper ─────────────────────────────────────────────────────

async def _fetch_all(client_method, graph_id: str, page_size: int = 200) -> list:
    """
    Paginate through all Zep graph objects using uuid_cursor.
    Works for both node.get_by_graph_id and edge.get_by_graph_id.
    """
    items = []
    cursor = None
    while True:
        kwargs: dict = {"graph_id": graph_id, "limit": page_size}
        if cursor is not None:
            kwargs["uuid_cursor"] = cursor
        page = await client_method(**kwargs)
        if not page:
            break
        items.extend(page)
        if len(page) < page_size:
            break
        cursor = page[-1].uuid_
    return items


# ── Zep → vis-network transformation ─────────────────────────────────────────

def _transform_zep_to_vis(project_id: str, zep_nodes: list, zep_edges: list) -> dict:
    """
    Convert EntityNode / EntityEdge objects from the Zep SDK into the
    vis-network compatible format the frontend expects.
    """
    # Load entity types from graph.json so Zep-extracted nodes inherit our
    # custom types (Actor, Policy, etc.) where the name matches.
    name_to_type = _load_entity_types(project_id)

    nodes = []
    entity_types: set[str] = set()

    for n in zep_nodes:
        etype = _resolve_entity_type(n, name_to_type)
        entity_types.add(etype)
        nodes.append({
            "id":         n.uuid_,
            "label":      n.name,
            "group":      etype,
            "title":      n.summary or "",
            "properties": n.attributes or {},
        })

    valid_uuids = {n.uuid_ for n in zep_nodes}

    edges = []
    for i, e in enumerate(zep_edges):
        # Skip facts that have been invalidated or expired
        if e.expired_at or e.invalid_at:
            continue
        # Skip edges whose endpoints are not in our node set
        if e.source_node_uuid not in valid_uuids or e.target_node_uuid not in valid_uuids:
            continue
        edges.append({
            "id":     e.uuid_,
            "from":   e.source_node_uuid,
            "to":     e.target_node_uuid,
            "label":  e.name or "RELATED_TO",
            "title":  e.fact or "",
            "arrows": "to",
        })

    entity_types_sorted = sorted(entity_types)
    return {
        "nodes": nodes,
        "edges": edges,
        "entity_types": entity_types_sorted,
        "stats": {
            "node_count":        len(nodes),
            "edge_count":        len(edges),
            "entity_type_count": len(entity_types_sorted),
        },
    }


def _resolve_entity_type(node, name_to_type: dict) -> str:
    """
    Determine the best entity type label for a Zep node.
    Priority:
      1. First non-generic label from Zep (e.g. "Policy", "Actor")
      2. Name match in graph.json entity types
      3. "Entity" as fallback
    """
    generic = {"Entity", "__Entity__", ""}
    for label in (node.labels or []):
        if label not in generic:
            return label
    # Fall back to name match from our original LLM extraction
    return name_to_type.get(node.name, "Entity")


# ── graph.json helpers ────────────────────────────────────────────────────────

def _load_entity_types(project_id: str) -> dict:
    """Return {entity_name: entity_type} from graph.json for name-based enrichment."""
    try:
        path = _graph_json_path(project_id)
        if not path.exists():
            return {}
        data = json.loads(path.read_text(encoding="utf-8"))
        return {
            e["name"]: e.get("type", "Entity")
            for e in data.get("entities", [])
            if "name" in e
        }
    except Exception:  # noqa: BLE001
        return {}


def _file_fallback(project_id: str) -> dict:
    """
    Read from graph.json. Used when Zep is unavailable, returns empty results,
    or the project was created before Zep integration.
    """
    path = _graph_json_path(project_id)
    if not path.exists():
        return {
            "nodes": [],
            "edges": [],
            "entity_types": [],
            "stats": {"node_count": 0, "edge_count": 0, "entity_type_count": 0},
        }

    data = json.loads(path.read_text(encoding="utf-8"))
    nodes: list[dict] = []
    entity_types: set[str] = set()

    for entity in data.get("entities", []):
        node_id = _slugify(entity.get("name", "unknown"))
        entity_type = entity.get("type", "Entity")
        entity_types.add(entity_type)
        nodes.append({
            "id":         node_id,
            "label":      entity.get("name", node_id),
            "group":      entity_type,
            "title":      entity.get("description", ""),
            "properties": entity,
        })

    edges: list[dict] = []
    for i, rel in enumerate(data.get("relationships", [])):
        edges.append({
            "id":     i,
            "from":   _slugify(rel.get("from", "")),
            "to":     _slugify(rel.get("to", "")),
            "label":  _short_label(rel.get("relationship", "")),
            "title":  rel.get("relationship", ""),
            "arrows": "to",
        })

    entity_types_sorted = sorted(entity_types)
    return {
        "nodes": nodes,
        "edges": edges,
        "entity_types": entity_types_sorted,
        "stats": {
            "node_count":        len(nodes),
            "edge_count":        len(edges),
            "entity_type_count": len(entity_types_sorted),
        },
    }


def _graph_json_path(project_id: str) -> Path:
    env_override = os.environ.get("DATA_PROJECTS_DIR")
    base = Path(env_override) if env_override else Path(__file__).parent.parent / "data" / "projects"
    return base / project_id / "graph.json"


def _slugify(name: str) -> str:
    if not name:
        return "unknown"
    return (
        name.lower()
        .strip()
        .replace(" ", "_")
        .replace("/", "_")
        .replace("-", "_")
        .replace(".", "_")
    )


def _short_label(fact: str) -> str:
    """Extract a short edge label from a relationship description."""
    if not fact:
        return "RELATED_TO"
    words = fact.split()
    if len(words) >= 3:
        label = f"{words[1]}_{words[2]}"
    elif len(words) >= 2:
        label = words[1]
    else:
        label = words[0]
    return label.upper().replace("-", "_")[:25]
