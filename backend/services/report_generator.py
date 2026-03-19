"""
report_generator.py — Generates structured (non-LLM) report data from simulation results.

Produces the tensions, per-segment insights, and recommendations tables that
appear in the wizard Results screen. Pure Python — no external dependencies.

Migrated from fortaris/backend/services/report_generator.py.
"""


def generate_report(stimulus: str, category: str, segment_data: dict) -> dict:
    """
    Build a structured report dict from completed simulation segment data.

    Args:
        stimulus:     The original stimulus text.
        category:     The scenario category.
        segment_data: Dict of {segment_id: {final_score, population_k, display_name,
                      role_type, last_response}}.

    Returns:
        Report dict with keys: stimulus, category, segments, tensions,
        recommendations, aggregate_score, population_total_k.
    """
    segments_out = []
    for seg_id, data in sorted(
        segment_data.items(), key=lambda x: x[1]["final_score"], reverse=True
    ):
        score = data["final_score"]
        role_type = data.get("role_type", "swing")
        role_labels = {
            "champion": "likely champion",
            "swing": "swing segment",
            "stress_test": "stress test",
        }
        bar_color = (
            "#2d7a4a" if score >= 75
            else "#d4900a" if score >= 50
            else "#b83030"
        )
        score_color = (
            "var(--green)" if score >= 75
            else "var(--amber)" if score >= 50
            else "var(--red)"
        )
        segments_out.append(
            {
                "id": seg_id,
                "display_name": data["display_name"],
                "score": score,
                "role_type": role_type,
                "role_label": role_labels.get(role_type, "segment"),
                "population_k": data["population_k"],
                "bar_color": bar_color,
                "score_color": score_color,
                "representative_quote": data.get("last_response", ""),
                "key_insight": _generate_insight(data["display_name"], score, role_type),
                "implications": _generate_implications(role_type, score),
            }
        )

    tensions = _build_tensions(segments_out)
    recommendations = _build_recommendations(segments_out)
    aggregate = _compute_weighted_aggregate(segment_data)

    return {
        "stimulus": stimulus,
        "category": category,
        "segments": segments_out,
        "tensions": tensions,
        "recommendations": recommendations,
        "aggregate_score": aggregate,
        "population_total_k": sum(d["population_k"] for d in segment_data.values()),
    }


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _generate_insight(name: str, score: int, role_type: str) -> str:
    if role_type == "champion":
        return (
            f"{name} responds strongly because this directly addresses their lived "
            f"experience. With {score}% intent, financial relief and value alignment "
            "are the primary drivers — not just awareness."
        )
    if role_type == "swing":
        return (
            f"{name} is open to this ({score}%) but conditional. Ambiguity around "
            "practical implications — pay rates, manager culture, or eligibility — "
            "is the primary barrier rather than fundamental opposition."
        )
    return (
        f"{name} scores {score}%, signalling genuine resistance. Their concerns are "
        "not irrational — they reflect fairness perceptions or operational worries "
        "that, if unaddressed, risk becoming vocal internal opposition."
    )


def _generate_implications(role_type: str, score: int) -> list[str]:
    if role_type == "champion":
        return [
            "Lead with: the most concrete and tangible benefit, stated in the first sentence.",
            "Watch for: this group will scrutinise fine print — ambiguity erodes trust fast.",
        ]
    if role_type == "swing":
        return [
            "Communication: remove ambiguity proactively — answer the practical questions before they ask.",
            "Watch for: manager culture matters as much as policy text for this group.",
        ]
    return [
        "Address directly: publish an operational plan that answers their practical concerns.",
        "Watch for: ignored concerns become the loudest internal voices — a small acknowledgement goes far.",
    ]


def _build_tensions(segments: list[dict]) -> list[dict]:
    tensions = []
    swing_below_70 = [s for s in segments if s["role_type"] == "swing" and s["score"] < 70]
    if swing_below_70:
        tensions.append(
            {
                "type": "risk",
                "title": "Policy vs culture gap",
                "body": (
                    f"{len(swing_below_70)} swing segment(s) score below 70%, suggesting the offer "
                    "sounds positive on paper but participants doubt they can act on it without "
                    "career or financial consequences. Announcement alone will not move these groups."
                ),
            }
        )
    champions = [s for s in segments if s["role_type"] == "champion" and s["score"] >= 70]
    if champions:
        tensions.append(
            {
                "type": "opportunity",
                "title": "Champion segments will amplify",
                "body": (
                    f"{len(champions)} segment(s) scored above 70% and are likely to actively "
                    "advocate. These groups share information with peers — leverage them as "
                    "early internal champions."
                ),
            }
        )
    return tensions


def _build_recommendations(segments: list[dict]) -> list[dict]:
    recs: list[dict] = []
    n = 1
    recs.append(
        {
            "n": n,
            "title": "Lead with the most concrete benefit in the headline",
            "desc": (
                "Multiple swing segments flagged ambiguity as their primary barrier. "
                "State the most specific and tangible aspect first — this single change "
                "resolves the most common hesitation."
            ),
        }
    )
    n += 1
    stress = [s for s in segments if s["role_type"] == "stress_test"]
    if stress:
        recs.append(
            {
                "n": n,
                "title": f"Address {stress[0]['display_name']} concerns proactively",
                "desc": (
                    f"This segment ({stress[0]['score']}% intent) raised concerns that could "
                    "become vocal resistance if ignored. Acknowledge their perspective "
                    "explicitly in communications."
                ),
            }
        )
        n += 1
    champions = [s for s in segments if s["role_type"] == "champion"]
    if champions:
        recs.append(
            {
                "n": n,
                "title": "Activate champion segments as early advocates",
                "desc": (
                    f"{champions[0]['display_name']} ({champions[0]['score']}% intent) will "
                    "actively share this with peers. Give them early access and clear language "
                    "to advocate."
                ),
            }
        )
        n += 1
    recs.append(
        {
            "n": n,
            "title": "Validate swing segments with a small human study",
            "desc": (
                "Swing segments with 50–70% synthetic intent are highest-value to validate "
                "with real respondents. A 6-person qualitative session would confirm these "
                "findings before full rollout."
            ),
        }
    )
    return recs


def _compute_weighted_aggregate(segment_data: dict) -> int:
    total_pop = sum(d["population_k"] for d in segment_data.values())
    if not total_pop:
        vals = [d["final_score"] for d in segment_data.values()]
        return round(sum(vals) / len(vals)) if vals else 50
    return round(
        sum(d["final_score"] * d["population_k"] for d in segment_data.values()) / total_pop
    )
