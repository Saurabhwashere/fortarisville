"""
test_benchmarks_api.py — HTTP endpoint tests for the benchmarks API.

Uses FastAPI's TestClient (sync) for all tests since the endpoints are
non-streaming and the real benchmark JSON files are present on disk.
"""

import pytest
from fastapi.testclient import TestClient

from backend.main import app

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

PERFECT_SCORES_VOICE = {
    "simulation_community_scores": {
        "Leading Lifestyles": {"mean": 3.8, "pct_positive": 68},
        "Metrotechs": {"mean": 3.9, "pct_positive": 72},
        "Aspirationals": {"mean": 2.9, "pct_positive": 42},
        "Hearth and Home": {"mean": 2.4, "pct_positive": 28},
        "Doing Fine": {"mean": 2.6, "pct_positive": 33},
        "Fair Go": {"mean": 2.2, "pct_positive": 22},
    }
}

WORST_SCORES = {
    "simulation_community_scores": {
        "Leading Lifestyles": {"mean": 1.0, "pct_positive": 0},
        "Metrotechs": {"mean": 1.0, "pct_positive": 0},
        "Aspirationals": {"mean": 1.0, "pct_positive": 0},
        "Hearth and Home": {"mean": 1.0, "pct_positive": 0},
        "Doing Fine": {"mean": 1.0, "pct_positive": 0},
        "Fair Go": {"mean": 1.0, "pct_positive": 0},
    }
}

VALID_MATCH_BANDS = {"Strong match", "Directional", "Divergent"}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


# ---------------------------------------------------------------------------
# GET /api/benchmarks (list)
# ---------------------------------------------------------------------------


def test_list_benchmarks_returns_200(client):
    response = client.get("/api/benchmarks")
    assert response.status_code == 200


def test_list_benchmarks_has_three_items(client):
    data = client.get("/api/benchmarks").json()
    assert len(data["benchmarks"]) == 3


def test_list_benchmarks_item_structure(client):
    data = client.get("/api/benchmarks").json()
    item = data["benchmarks"][0]
    for key in ("id", "title", "description", "category", "date", "data_source", "scenario_text"):
        assert key in item, f"Missing key: {key}"


def test_list_benchmarks_no_real_outcome(client):
    """real_outcome must NOT be exposed in the list endpoint."""
    data = client.get("/api/benchmarks").json()
    for item in data["benchmarks"]:
        assert "real_outcome" not in item


# ---------------------------------------------------------------------------
# GET /api/benchmarks/{id} (detail)
# ---------------------------------------------------------------------------


def test_get_voice_referendum(client):
    response = client.get("/api/benchmarks/voice_referendum_2023")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "voice_referendum_2023"
    assert "real_outcome" in data


def test_get_ev_fbt(client):
    response = client.get("/api/benchmarks/ev_fbt_removal_2024")
    assert response.status_code == 200
    data = response.json()
    assert "real_outcome" in data
    assert "community_sentiments" in data["real_outcome"]
    assert len(data["real_outcome"]["community_sentiments"]) == 6


def test_get_cost_of_living(client):
    response = client.get("/api/benchmarks/cost_of_living_2024")
    assert response.status_code == 200


def test_get_benchmark_not_found(client):
    response = client.get("/api/benchmarks/nonexistent_xyz")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


# ---------------------------------------------------------------------------
# POST /api/benchmarks/{id}/compare
# ---------------------------------------------------------------------------


def test_compare_perfect_scores(client):
    response = client.post(
        "/api/benchmarks/voice_referendum_2023/compare",
        json=PERFECT_SCORES_VOICE,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["accuracy_pct"] > 80
    for c in data["communities"]:
        assert c["match_band"] == "Strong match"


def test_compare_worst_scores(client):
    response = client.post(
        "/api/benchmarks/voice_referendum_2023/compare",
        json=WORST_SCORES,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["accuracy_pct"] == 0.0
    for c in data["communities"]:
        assert c["match_band"] == "Divergent"


def test_compare_response_fields(client):
    response = client.post(
        "/api/benchmarks/voice_referendum_2023/compare",
        json=PERFECT_SCORES_VOICE,
    )
    data = response.json()
    for field in ("benchmark_id", "benchmark_title", "overall_mae", "accuracy_pct", "summary", "communities"):
        assert field in data, f"Missing field: {field}"


def test_compare_communities_array_length(client):
    response = client.post(
        "/api/benchmarks/voice_referendum_2023/compare",
        json=PERFECT_SCORES_VOICE,
    )
    data = response.json()
    assert len(data["communities"]) == 6


def test_compare_community_item_fields(client):
    response = client.post(
        "/api/benchmarks/voice_referendum_2023/compare",
        json=PERFECT_SCORES_VOICE,
    )
    data = response.json()
    for item in data["communities"]:
        for field in ("community", "predicted_mean", "actual_mean", "mae", "match_band",
                      "predicted_pct_positive", "actual_pct_positive"):
            assert field in item, f"Missing field in community item: {field}"


def test_compare_match_band_values(client):
    response = client.post(
        "/api/benchmarks/voice_referendum_2023/compare",
        json=PERFECT_SCORES_VOICE,
    )
    data = response.json()
    for c in data["communities"]:
        assert c["match_band"] in VALID_MATCH_BANDS, f"Unknown match_band: {c['match_band']}"


def test_compare_nonexistent_benchmark(client):
    response = client.post(
        "/api/benchmarks/fake_id/compare",
        json=PERFECT_SCORES_VOICE,
    )
    assert response.status_code == 404


def test_compare_missing_body(client):
    """Empty body → 422 (Pydantic validation error)."""
    response = client.post("/api/benchmarks/voice_referendum_2023/compare", json={})
    assert response.status_code == 422


def test_compare_benchmark_id_in_response(client):
    response = client.post(
        "/api/benchmarks/voice_referendum_2023/compare",
        json=PERFECT_SCORES_VOICE,
    )
    data = response.json()
    assert data["benchmark_id"] == "voice_referendum_2023"


def test_compare_overall_mae_is_float(client):
    response = client.post(
        "/api/benchmarks/voice_referendum_2023/compare",
        json=PERFECT_SCORES_VOICE,
    )
    data = response.json()
    assert isinstance(data["overall_mae"], (int, float))


def test_compare_summary_is_non_empty_string(client):
    response = client.post(
        "/api/benchmarks/voice_referendum_2023/compare",
        json=PERFECT_SCORES_VOICE,
    )
    data = response.json()
    assert isinstance(data["summary"], str)
    assert len(data["summary"]) > 0


def test_get_voice_referendum_has_scenario_text(client):
    response = client.get("/api/benchmarks/voice_referendum_2023")
    data = response.json()
    assert "scenario_text" in data
    assert len(data["scenario_text"]) > 0
