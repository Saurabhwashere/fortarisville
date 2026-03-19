"""
Run once to backfill existing projects into Zep.
Usage: python backend/scripts/backfill_zep.py
"""
import asyncio
import json
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


async def backfill():
    from zep_cloud.client import AsyncZep

    client = AsyncZep(api_key=os.environ["ZEP_API_KEY"])

    projects_dir = Path("backend/data/projects")

    for project_dir in sorted(projects_dir.iterdir()):
        if not project_dir.is_dir():
            continue

        graph_path = project_dir / "graph.json"
        if not graph_path.exists():
            print(f"Skipping {project_dir.name} — no graph.json")
            continue

        project_id = project_dir.name
        raw_text = graph_path.read_text(encoding="utf-8")
        data = json.loads(raw_text)

        print(f"Backfilling {project_id}...")
        try:
            # Create graph (idempotent — ignore if it already exists)
            try:
                await client.graph.create(graph_id=project_id)
            except Exception:
                pass  # already exists

            # Store full graph JSON
            await client.graph.add(
                graph_id=project_id,
                type="json",
                data=raw_text,
            )

            # Store each entity as plain text for richer node indexing
            for entity in data.get("entities", []):
                await client.graph.add(
                    graph_id=project_id,
                    type="text",
                    data=(
                        f"{entity['name']} is a "
                        f"{entity.get('type', 'entity')}. "
                        f"{entity.get('description', '')}"
                    ),
                )

            # Write metadata marker
            metadata_path = project_dir / "graph_metadata.json"
            metadata_path.write_text(
                json.dumps({"zep_graph_id": project_id}),
                encoding="utf-8",
            )

            print(f"  ✓ {project_id} backfilled ({len(data.get('entities', []))} entities)")
        except Exception as e:
            print(f"  ✗ {project_id} failed: {e}")


asyncio.run(backfill())
