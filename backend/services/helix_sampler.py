"""
helix_sampler.py — Weighted sampling from the Helix persona dataset.

The JSON file is loaded once at import time via functools.lru_cache.
"""

import json
import random
from functools import lru_cache
from pathlib import Path

from backend.models.persona import Persona, Demographics, Psychographics

_DATA_PATH = Path(__file__).parent.parent / "data" / "employee_personas.json"

# ---------------------------------------------------------------------------
# Internal data structures
# ---------------------------------------------------------------------------


class _PersonaRecord:
    """Lightweight container bundling a Persona with its community and weight."""

    __slots__ = ("persona", "community", "weight")

    def __init__(self, persona: Persona, community: str, weight: float) -> None:
        self.persona = persona
        self.community = community
        self.weight = weight


@lru_cache(maxsize=1)
def _load_data() -> tuple[list[_PersonaRecord], dict[str, list[_PersonaRecord]]]:
    """
    Parse helix_personas.json and return:
      - all_records: flat list of all _PersonaRecord objects
      - by_community: dict mapping community name → list of _PersonaRecord
    """
    with open(_DATA_PATH, encoding="utf-8") as fh:
        raw = json.load(fh)

    all_records: list[_PersonaRecord] = []
    by_community: dict[str, list[_PersonaRecord]] = {}

    for community in raw["communities"]:
        community_name: str = community["name"]
        by_community[community_name] = []

        for p in community["personas"]:
            # Build Demographics from the fields that map to the Pydantic model.
            # The JSON uses different keys (age_skew, dwelling, etc.) so we only
            # map what directly fits; the raw dict is preserved in Persona.extra.
            raw_demo = p.get("demographics") or {}
            demographics = Demographics(
                location=raw_demo.get("location"),
            )

            # Build Psychographics from mappable fields.
            raw_psycho = p.get("psychographics") or {}
            psychographics = Psychographics(
                values=raw_psycho.get("values"),
            )

            # Collect all additional JSON fields that don't have a direct
            # Persona model field into the generic extra dict.
            extra: dict = {
                "community": community_name,
                "population_pct": p.get("population_pct"),
            }
            for key in (
                "population_k",
                "avg_household_income",
                "summary",
                "thought_cloud",
                "likes",
                "media",
                "occupations",
            ):
                if key in p:
                    extra[key] = p[key]

            # Preserve raw demographics/psychographics dicts for full fidelity.
            if raw_demo:
                extra["raw_demographics"] = raw_demo
            if raw_psycho:
                extra["raw_psychographics"] = raw_psycho

            persona = Persona(
                id=p.get("id"),
                name=p.get("name"),
                demographics=demographics,
                psychographics=psychographics,
                backstory=p.get("llm_persona_prompt"),
                extra=extra,
            )

            weight = float(p.get("population_pct", 0))
            record = _PersonaRecord(
                persona=persona, community=community_name, weight=weight
            )
            all_records.append(record)
            by_community[community_name].append(record)

    return all_records, by_community


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def weighted_sample(n: int) -> list[Persona]:
    """
    Return a list of n Persona objects sampled proportionally to population_pct.

    For n >= 50, guarantees all 5 role communities are represented by sampling
    at least 1 persona from each community first, then filling the remainder
    proportionally from the full pool.

    Args:
        n: Number of personas to sample.

    Returns:
        List of Pydantic Persona objects (may contain duplicates for large n).
    """
    all_records, by_community = _load_data()
    weights = [r.weight for r in all_records]

    if n >= 50:
        result_records: list[_PersonaRecord] = []

        # Phase 1: one guaranteed draw from each community.
        for community_records in by_community.values():
            community_weights = [r.weight for r in community_records]
            result_records.extend(
                random.choices(community_records, weights=community_weights, k=1)
            )

        # Phase 2: fill remainder from the full pool proportionally.
        remainder = n - len(result_records)
        if remainder > 0:
            result_records.extend(
                random.choices(all_records, weights=weights, k=remainder)
            )
    else:
        result_records = random.choices(all_records, weights=weights, k=n)

    return [r.persona for r in result_records]


def get_community_breakdown(personas: list[Persona]) -> dict:
    """
    Summarise how many personas come from each community.

    Args:
        personas: List of Persona objects (as returned by weighted_sample).

    Returns:
        Dict of the form::

            {
                "Leading Lifestyles": {"count": 120, "pct": 24.0},
                ...
            }
    """
    counts: dict[str, int] = {}
    total = len(personas)

    for persona in personas:
        community = (
            persona.extra.get("community", "Unknown") if persona.extra else "Unknown"
        )
        counts[community] = counts.get(community, 0) + 1

    if total == 0:
        return {}

    return {
        community: {
            "count": count,
            "pct": round(count / total * 100, 2),
        }
        for community, count in counts.items()
    }


def get_persona_by_id(persona_id: str) -> Persona | None:
    """
    Look up a single Persona by its string id.

    Args:
        persona_id: The persona id string (e.g. "101").

    Returns:
        The matching Persona, or None if not found.
    """
    all_records, _ = _load_data()
    for record in all_records:
        if record.persona.id == persona_id:
            return record.persona
    return None
