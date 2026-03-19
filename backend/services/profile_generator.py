"""
profile_generator.py — Convert a Persona into an OASISProfile for simulation.

The system_prompt is taken VERBATIM from persona.backstory (which holds the
llm_persona_prompt from helix_personas.json as loaded by helix_sampler).

Community, progressiveness, and spending_level are extracted from the nested
extra dict that helix_sampler populates at load time.
"""

from uuid import uuid4

from backend.models.persona import Persona
from backend.models.simulation import OASISProfile


async def generate_profile(persona: Persona) -> OASISProfile:
    """
    Convert a Persona object into an OASISProfile.

    Args:
        persona: A Persona as returned by helix_sampler.weighted_sample.

    Returns:
        An OASISProfile with all fields populated.
    """
    extra = persona.extra or {}

    # agent_id: persona.id + "-" + first 8 chars of a fresh uuid4
    persona_id = persona.id or "unknown"
    agent_id = f"{persona_id}-{str(uuid4())[:8]}"

    # system_prompt: the verbatim llm_persona_prompt stored as persona.backstory
    system_prompt = persona.backstory or ""

    # community, progressiveness, spending_level come from helix_sampler's extra dict.
    # helix_sampler stores community directly in extra["community"].
    # progressiveness and spending_level are in extra["raw_psychographics"].
    community = extra.get("community", "Unknown")

    raw_psycho = extra.get("raw_psychographics") or {}
    progressiveness = raw_psycho.get("progressiveness", "unknown")
    spending_level = raw_psycho.get("spending_level", "unknown")

    # population_weight: persona.extra["population_pct"]
    population_weight = float(extra.get("population_pct") or 0.0)

    return OASISProfile(
        agent_id=agent_id,
        system_prompt=system_prompt,
        persona_id=persona_id,
        persona_name=persona.name or "Unknown",
        community=community,
        progressiveness=progressiveness,
        spending_level=spending_level,
        population_weight=population_weight,
    )
