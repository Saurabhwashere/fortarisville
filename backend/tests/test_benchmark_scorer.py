"""
test_benchmark_scorer.py — Pure unit tests for benchmark_scorer.py.

No mocking needed — the scorer is a deterministic pure function.

Pass criteria per test are documented inline.
"""

import pytest

from backend.services.benchmark_scorer import BenchmarkComparison, _match_band, compare

# ---------------------------------------------------------------------------
# Test data
# ---------------------------------------------------------------------------

REAL_OUTCOME = {
    "community_sentiments": {
        "Leading Lifestyles": {"mean_1to5": 3.8, "pct_positive": 68},
        "Metrotechs": {"mean_1to5": 3.9, "pct_positive": 72},
        "Aspirationals": {"mean_1to5": 2.9, "pct_positive": 42},
        "Hearth and Home": {"mean_1to5": 2.4, "pct_positive": 28},
        "Doing Fine": {"mean_1to5": 2.6, "pct_positive": 33},
        "Fair Go": {"mean_1to5": 2.2, "pct_positive": 22},
    }
}

PERFECT_SIM_SCORES = {
    "Leading Lifestyles": {"mean": 3.8, "pct_positive": 68},
    "Metrotechs": {"mean": 3.9, "pct_positive": 72},
    "Aspirationals": {"mean": 2.9, "pct_positive": 42},
    "Hearth and Home": {"mean": 2.4, "pct_positive": 28},
    "Doing Fine": {"mean": 2.6, "pct_positive": 33},
    "Fair Go": {"mean": 2.2, "pct_positive": 22},
}


# ---------------------------------------------------------------------------
# _match_band tests
# ---------------------------------------------------------------------------


def test_match_band_strong():
    """MAE 0.3 → 'Strong match' (< 0.5)."""
    assert _match_band(0.3) == "Strong match"


def test_match_band_directional():
    """MAE 0.7 → 'Directional' (0.5 ≤ mae ≤ 1.0)."""
    assert _match_band(0.7) == "Directional"


def test_match_band_divergent():
    """MAE 1.1 → 'Divergent' (> 1.0)."""
    assert _match_band(1.1) == "Divergent"


def test_match_band_boundary_0_5():
    """Boundary: MAE exactly 0.5 → 'Directional' (not 'Strong match')."""
    assert _match_band(0.5) == "Directional"


def test_match_band_boundary_1_0():
    """Boundary: MAE exactly 1.0 → 'Directional' (≤ 1.0, not 'Divergent')."""
    assert _match_band(1.0) == "Directional"


# ---------------------------------------------------------------------------
# compare() — perfect / all-divergent / partial
# ---------------------------------------------------------------------------


def test_compare_perfect_match():
    """Predicted == actual for all 6 → overall_mae==0.0, accuracy_pct==100.0."""
    result = compare(PERFECT_SIM_SCORES, REAL_OUTCOME)
    assert result.overall_mae == 0.0
    assert result.accuracy_pct == 100.0


def test_compare_all_divergent():
    """All predicted=1.0, actual varies → all 'Divergent', accuracy_pct==0.0."""
    sim_scores = {
        community: {"mean": 1.0, "pct_positive": 0}
        for community in REAL_OUTCOME["community_sentiments"]
    }
    result = compare(sim_scores, REAL_OUTCOME)
    assert result.accuracy_pct == 0.0
    for c in result.communities:
        assert c.match_band == "Divergent"


def test_compare_partial_accuracy():
    """3 communities with MAE < 0.5, 3 with MAE > 1.0 → accuracy_pct == 50.0."""
    # Use real values for 3 communities (MAE=0), then deviate by 2.0 for 3
    real_sentiments = REAL_OUTCOME["community_sentiments"]
    communities = list(real_sentiments.keys())

    sim_scores = {}
    for i, community in enumerate(communities):
        real_mean = real_sentiments[community]["mean_1to5"]
        if i < 3:
            sim_scores[community] = {"mean": real_mean, "pct_positive": 50}  # MAE=0
        else:
            sim_scores[community] = {"mean": max(1.0, real_mean - 2.0), "pct_positive": 50}  # MAE>1.0

    result = compare(sim_scores, REAL_OUTCOME)
    assert result.accuracy_pct == 50.0


def test_compare_empty_real_outcome():
    """real_outcome={} → BenchmarkComparison with empty communities, no crash."""
    result = compare(PERFECT_SIM_SCORES, {})
    assert isinstance(result, BenchmarkComparison)
    assert result.communities == []
    assert result.overall_mae == 0.0


def test_compare_missing_sim_community():
    """Sim has no entry for 'Fair Go' → uses default mean=3.0, no KeyError."""
    sim_without_fair_go = {k: v for k, v in PERFECT_SIM_SCORES.items() if k != "Fair Go"}
    result = compare(sim_without_fair_go, REAL_OUTCOME)

    fair_go_actual = REAL_OUTCOME["community_sentiments"]["Fair Go"]["mean_1to5"]
    expected_mae = abs(3.0 - fair_go_actual)

    fair_go_community = next(c for c in result.communities if c.community == "Fair Go")
    assert fair_go_community.predicted_mean == 3.0
    assert round(fair_go_community.mae, 3) == round(expected_mae, 3)


def test_communities_list_length():
    """REAL_OUTCOME has 6 communities → comparison.communities has 6 items."""
    result = compare(PERFECT_SIM_SCORES, REAL_OUTCOME)
    assert len(result.communities) == 6


def test_summary_mentions_best_community():
    """The community with lowest MAE appears in comparison.summary."""
    result = compare(PERFECT_SIM_SCORES, REAL_OUTCOME)
    # All are perfect → any community name can be best; summary should mention at least one
    community_names = [c.community for c in result.communities]
    assert any(name in result.summary for name in community_names)


def test_summary_mentions_worst_community():
    """The community with highest MAE appears in comparison.summary."""
    sim_scores = dict(PERFECT_SIM_SCORES)
    # Make Fair Go strongly divergent
    sim_scores["Fair Go"] = {"mean": 5.0, "pct_positive": 100}
    result = compare(sim_scores, REAL_OUTCOME)
    assert "Fair Go" in result.summary


def test_mae_is_absolute():
    """pred > actual (negative delta) → MAE is still positive."""
    sim_scores = {"Leading Lifestyles": {"mean": 5.0, "pct_positive": 100}}
    real = {"community_sentiments": {"Leading Lifestyles": {"mean_1to5": 3.0, "pct_positive": 50}}}
    result = compare(sim_scores, real)
    assert result.communities[0].mae > 0


def test_compare_strong_match_band():
    """Communities with MAE < 0.5 are labelled 'Strong match'."""
    result = compare(PERFECT_SIM_SCORES, REAL_OUTCOME)
    for c in result.communities:
        assert c.match_band == "Strong match"


def test_compare_response_has_summary_string():
    """BenchmarkComparison.summary is a non-empty string."""
    result = compare(PERFECT_SIM_SCORES, REAL_OUTCOME)
    assert isinstance(result.summary, str)
    assert len(result.summary) > 0


def test_overall_mae_rounded_to_3dp():
    """overall_mae is rounded to at most 3 decimal places."""
    result = compare(PERFECT_SIM_SCORES, REAL_OUTCOME)
    # Round-trip: result.overall_mae == round(result.overall_mae, 3)
    assert result.overall_mae == round(result.overall_mae, 3)


def test_match_band_zero_mae():
    """MAE 0.0 → 'Strong match'."""
    assert _match_band(0.0) == "Strong match"


def test_compare_accuracy_pct_between_0_and_100():
    """accuracy_pct is always in [0, 100]."""
    result = compare(PERFECT_SIM_SCORES, REAL_OUTCOME)
    assert 0.0 <= result.accuracy_pct <= 100.0
