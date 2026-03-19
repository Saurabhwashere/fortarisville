"""
conftest.py — Shared pytest fixtures for Fortarisville backend tests.

Sets required environment variables before any app lifespan runs so that
FastAPI's startup validator does not call sys.exit(1) during test collection.
"""

import os

import pytest

# ---------------------------------------------------------------------------
# Required env vars — set at module level so they're visible to all imports
# ---------------------------------------------------------------------------

os.environ.setdefault("OPENAI_API_KEY", "test-openai-key")
os.environ.setdefault("ZEP_API_KEY", "test-zep-key")
os.environ.setdefault("AGENT_MODEL", "gpt-4o-mini")
os.environ.setdefault("REPORT_MODEL", "gpt-4o-mini")


@pytest.fixture(autouse=True)
def _ensure_env_vars(monkeypatch):
    """Ensure required env vars are always present regardless of test order."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai-key")
    monkeypatch.setenv("ZEP_API_KEY", "test-zep-key")
    monkeypatch.setenv("AGENT_MODEL", "gpt-4o-mini")
    monkeypatch.setenv("REPORT_MODEL", "gpt-4o-mini")
