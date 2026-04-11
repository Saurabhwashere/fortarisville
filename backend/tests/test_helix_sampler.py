"""
Tests for backend/services/helix_sampler.py.

Uses the real employee_personas.json — no mocking needed.
"""

import json
from pathlib import Path

import pytest

from backend.services.helix_sampler import (
    get_community_breakdown,
    get_persona_by_id,
    weighted_sample,
)

# ---------------------------------------------------------------------------
# Helpers / fixtures
# ---------------------------------------------------------------------------

_DATA_PATH = Path(__file__).parent.parent / "data" / "employee_personas.json"

# Computed once from the raw JSON so tests stay in sync with the source file.
def _load_community_expected_pcts() -> dict[str, float]:
    """Return {community_name: expected_population_pct} from the raw JSON."""
    with open(_DATA_PATH, encoding="utf-8") as fh:
        raw = json.load(fh)

    # Sum persona-level population_pct within each community.
    totals: dict[str, float] = {}
    grand_total = 0.0
    for community in raw["communities"]:
        cname = community["name"]
        csum = sum(p["population_pct"] for p in community["personas"])
        totals[cname] = csum
        grand_total += csum

    # Normalise to 100 so we can compare against get_community_breakdown output.
    return {name: (v / grand_total) * 100 for name, v in totals.items()}


_EXPECTED_PCTS = _load_community_expected_pcts()
_ALL_COMMUNITIES = list(_EXPECTED_PCTS.keys())

# A known persona from the JSON (id="101", name="Bluechip", community="Leading Lifestyles").
_KNOWN_PERSONA_ID = "101"
_KNOWN_PERSONA_NAME = "Bluechip"
_KNOWN_PERSONA_COMMUNITY = "Leading Lifestyles"


# ---------------------------------------------------------------------------
# Tests: weighted_sample
# ---------------------------------------------------------------------------


def test_sample_of_one_returns_exactly_one_persona():
    """weighted_sample(1) must return a list of exactly one Persona."""
    result = weighted_sample(1)
    assert isinstance(result, list)
    assert len(result) == 1


def test_sample_size_is_respected():
    """weighted_sample(n) returns exactly n personas for various n."""
    for n in (5, 10, 50, 100):
        result = weighted_sample(n)
        assert len(result) == n, f"Expected {n} personas, got {len(result)}"


def test_all_six_communities_present_in_sample_of_50():
    """For n >= 50, every community must appear at least once."""
    result = weighted_sample(50)
    breakdown = get_community_breakdown(result)
    present = set(breakdown.keys())
    for community in _ALL_COMMUNITIES:
        assert community in present, (
            f"Community '{community}' missing from sample of 50 (got: {present})"
        )


def test_all_six_communities_present_in_sample_of_100():
    """Robustness check: all 6 communities present in a 100-persona sample."""
    result = weighted_sample(100)
    breakdown = get_community_breakdown(result)
    present = set(breakdown.keys())
    for community in _ALL_COMMUNITIES:
        assert community in present, (
            f"Community '{community}' missing from sample of 100 (got: {present})"
        )


def test_large_sample_community_distribution_within_5_percent():
    """
    A sample of 500 should reflect population_pct proportions within ±5 percentage
    points for each community.
    """
    sample = weighted_sample(500)
    breakdown = get_community_breakdown(sample)

    for community, expected_pct in _EXPECTED_PCTS.items():
        actual_pct = breakdown.get(community, {}).get("pct", 0.0)
        diff = abs(actual_pct - expected_pct)
        assert diff <= 5.0, (
            f"Community '{community}': expected ~{expected_pct:.1f}%, "
            f"got {actual_pct:.1f}% (diff={diff:.1f}% > 5%)"
        )


def test_large_sample_count_within_5_percent():
    """
    For each community, the raw count in a 500-sample should be within 5% of
    the expected count (i.e. |actual_count - expected_count| / 500 <= 0.05).
    """
    n = 500
    sample = weighted_sample(n)
    breakdown = get_community_breakdown(sample)

    for community, expected_pct in _EXPECTED_PCTS.items():
        expected_count = (expected_pct / 100) * n
        actual_count = breakdown.get(community, {}).get("count", 0)
        diff_pct = abs(actual_count - expected_count) / n * 100
        assert diff_pct <= 5.0, (
            f"Community '{community}': expected ~{expected_count:.0f} personas, "
            f"got {actual_count} (diff={diff_pct:.1f}% of total > 5%)"
        )


# ---------------------------------------------------------------------------
# Tests: get_community_breakdown
# ---------------------------------------------------------------------------


def test_community_breakdown_percentages_sum_to_100():
    """Percentages returned by get_community_breakdown must sum to 100 ± 0.5."""
    sample = weighted_sample(200)
    breakdown = get_community_breakdown(sample)
    total_pct = sum(v["pct"] for v in breakdown.values())
    assert abs(total_pct - 100.0) <= 0.5, (
        f"Breakdown pcts sum to {total_pct:.2f}, expected 100 ± 0.5"
    )


def test_community_breakdown_empty_list():
    """get_community_breakdown([]) returns an empty dict."""
    assert get_community_breakdown([]) == {}


def test_community_breakdown_structure():
    """Each entry in breakdown has 'count' (int) and 'pct' (float) keys."""
    sample = weighted_sample(10)
    breakdown = get_community_breakdown(sample)
    for community, stats in breakdown.items():
        assert "count" in stats, f"'count' missing for '{community}'"
        assert "pct" in stats, f"'pct' missing for '{community}'"
        assert isinstance(stats["count"], int), f"count not int for '{community}'"
        assert isinstance(stats["pct"], float), f"pct not float for '{community}'"


# ---------------------------------------------------------------------------
# Tests: get_persona_by_id
# ---------------------------------------------------------------------------


def test_get_persona_by_id_returns_none_for_unknown_id():
    """get_persona_by_id with an unrecognised id returns None."""
    result = get_persona_by_id("999999")
    assert result is None


def test_get_persona_by_id_returns_none_for_empty_string():
    """get_persona_by_id with an empty string returns None."""
    result = get_persona_by_id("")
    assert result is None


def test_get_persona_by_id_returns_correct_persona():
    """get_persona_by_id('101') returns the Bluechip persona from Leading Lifestyles."""
    persona = get_persona_by_id(_KNOWN_PERSONA_ID)
    assert persona is not None, f"Persona with id='{_KNOWN_PERSONA_ID}' not found"
    assert persona.id == _KNOWN_PERSONA_ID
    assert persona.name == _KNOWN_PERSONA_NAME
    assert persona.extra is not None
    assert persona.extra.get("community") == _KNOWN_PERSONA_COMMUNITY


def test_get_persona_by_id_persona_has_backstory():
    """The known persona should have an llm_persona_prompt stored as backstory."""
    persona = get_persona_by_id(_KNOWN_PERSONA_ID)
    assert persona is not None
    assert persona.backstory is not None
    assert len(persona.backstory) > 0
