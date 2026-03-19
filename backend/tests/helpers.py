"""
helpers.py — Shared test helpers for Fortarisville backend tests.

Provides SSE event parsing used by quickscan and cascade API tests.
"""

import json


def parse_sse_text(body: str) -> list[dict]:
    """
    Parse an SSE response body into a list of event dicts.

    Handles the ``data: {...}\\n\\n`` format emitted by quickscan and cascade endpoints.
    Skips lines that are not ``data:`` prefixed and the terminal ``{"done": true}`` sentinel.
    """
    events: list[dict] = []
    for line in body.splitlines():
        line = line.strip()
        if not line.startswith("data: "):
            continue
        payload = line[6:].strip()
        if not payload:
            continue
        try:
            parsed = json.loads(payload)
            events.append(parsed)
        except json.JSONDecodeError:
            pass
    return events


def events_of_type(events: list[dict], event_type: str) -> list[dict]:
    """Return all events with matching 'event' key."""
    return [e for e in events if e.get("event") == event_type]


def first_event(events: list[dict], event_type: str) -> dict | None:
    """Return the first event with matching 'event' key, or None."""
    matches = events_of_type(events, event_type)
    return matches[0] if matches else None
