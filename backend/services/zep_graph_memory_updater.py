"""
zep_graph_memory_updater.py — Feeds agent-generated content back into Zep
after each simulation round so the knowledge graph enriches itself during
the simulation.

Modelled on MiroFish's zep_graph_memory_updater.py.

IMPORTANT: This service must NEVER block or break the simulation.
Every Zep call is fire-and-forget. If Zep is slow or fails, the
simulation continues normally.
"""

import asyncio
import logging
import os
import sqlite3

logger = logging.getLogger(__name__)

try:
    from zep_cloud.client import AsyncZep  # type: ignore
    _ZEP_AVAILABLE = True
except ModuleNotFoundError:
    AsyncZep = None  # type: ignore
    _ZEP_AVAILABLE = False
    logger.warning("zep_cloud not installed — simulation memory updates will be skipped.")

# Module-level client — initialised once
_client = None


def _get_client():
    global _client
    if not _ZEP_AVAILABLE:
        raise RuntimeError("zep_cloud is not installed in this environment.")
    if _client is None:
        _client = AsyncZep(api_key=os.environ["ZEP_API_KEY"])
    return _client


async def update_graph_from_round(
    project_id: str,
    db_path: str,
    round_num: int,
    last_post_id: int = 0,
    last_comment_id: int = 0,
) -> tuple[int, int]:
    """
    Read new posts and comments written by agents in this round from the
    OASIS SQLite database, then feed them to Zep as plain text so Zep
    automatically extracts new entities and relationships and adds them
    to the project's knowledge graph.

    Returns (new_last_post_id, new_last_comment_id) as the high-water
    marks for the next call.

    NEVER raises — all errors are logged and the original high-water
    marks are returned unchanged on failure.
    """
    try:
        if not os.path.exists(db_path):
            logger.warning(
                "OASIS db not found at %s, skipping memory update round %d",
                db_path,
                round_num,
            )
            return last_post_id, last_comment_id

        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row

        # --- Read new posts ---
        # OASIS Reddit platform stores posts in 'post' table:
        #   post_id, user_id, content, created_at, num_likes, …
        try:
            posts = conn.execute(
                """
                SELECT post_id, content
                FROM post
                WHERE post_id > ?
                  AND content IS NOT NULL
                  AND length(trim(content)) > 15
                ORDER BY post_id ASC
                LIMIT 200
                """,
                (last_post_id,),
            ).fetchall()
        except sqlite3.OperationalError:
            posts = []

        # --- Read new comments ---
        # OASIS stores comments in 'comment' table:
        #   comment_id, post_id, user_id, content, created_at, …
        try:
            comments = conn.execute(
                """
                SELECT comment_id, content
                FROM comment
                WHERE comment_id > ?
                  AND content IS NOT NULL
                  AND length(trim(content)) > 15
                ORDER BY comment_id ASC
                LIMIT 200
                """,
                (last_comment_id,),
            ).fetchall()
        except sqlite3.OperationalError:
            comments = []

        conn.close()

        if not posts and not comments:
            logger.debug("Round %d: no new content to feed to Zep", round_num)
            return last_post_id, last_comment_id

        client = _get_client()

        # --- Feed posts to Zep ---
        post_tasks = []
        new_last_post_id = last_post_id

        for row in posts:
            post_id = row["post_id"]
            content = row["content"].strip()
            new_last_post_id = max(new_last_post_id, post_id)
            post_tasks.append(
                client.graph.add(
                    graph_id=project_id,
                    type="text",
                    data=f"[Simulation round {round_num} — agent post] {content}",
                )
            )

        # --- Feed comments to Zep ---
        comment_tasks = []
        new_last_comment_id = last_comment_id

        for row in comments:
            comment_id = row["comment_id"]
            content = row["content"].strip()
            new_last_comment_id = max(new_last_comment_id, comment_id)
            comment_tasks.append(
                client.graph.add(
                    graph_id=project_id,
                    type="text",
                    data=f"[Simulation round {round_num} — agent comment] {content}",
                )
            )

        # Run all Zep writes concurrently; individual failures don't raise
        all_tasks = post_tasks + comment_tasks
        if all_tasks:
            results = await asyncio.gather(*all_tasks, return_exceptions=True)
            failures = [r for r in results if isinstance(r, Exception)]
            if failures:
                logger.warning(
                    "Round %d: %d Zep write(s) failed (non-fatal): %s",
                    round_num,
                    len(failures),
                    failures[0],
                )

        logger.info(
            "Round %d: fed %d posts + %d comments to Zep graph for project %s",
            round_num,
            len(posts),
            len(comments),
            project_id,
        )

        return new_last_post_id, new_last_comment_id

    except Exception as exc:  # noqa: BLE001
        # Catch-all — simulation must never fail due to Zep
        logger.warning(
            "zep_graph_memory_updater round %d failed (non-fatal): %s",
            round_num,
            exc,
        )
        return last_post_id, last_comment_id


async def write_simulation_summary(
    project_id: str,
    simulation_id: str,
    community_breakdown: dict,
    key_themes: list[str],
    rounds_completed: int,
) -> None:
    """
    After simulation completes, write a high-level summary to Zep.
    Adds community-level insights as graph facts so the ReportAgent
    can query them via Zep context retrieval.

    Non-fatal — wrapped in try/except.
    """
    try:
        client = _get_client()

        community_lines = []
        for community, data in community_breakdown.items():
            count = data.get("count", 0)
            pct = data.get("pct", 0)
            community_lines.append(
                f"{community} ({pct:.1f}% of population, {count} agents participated)"
            )

        summary_text = (
            f"Simulation {simulation_id} completed {rounds_completed} rounds. "
            f"Community participation: {'; '.join(community_lines)}. "
            f"Key themes that emerged: "
            f"{', '.join(key_themes[:10]) if key_themes else 'none recorded'}."
        )

        await client.graph.add(
            graph_id=project_id,
            type="text",
            data=summary_text,
        )

        logger.info(
            "Simulation summary written to Zep for project %s", project_id
        )

    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Failed to write simulation summary to Zep (non-fatal): %s", exc
        )
