"""
helix_to_oasis.py — Convert Helix Persona objects into OASIS Reddit profile dicts.

No LLM calls — pure mapping using hardcoded name tables and lookup dicts.
"""

import json
import random
import re
from pathlib import Path

from backend.models.persona import Persona

# ---------------------------------------------------------------------------
# MBTI lookup keyed on psychographics.values[0]
# ---------------------------------------------------------------------------

_MBTI_MAP: dict[str, str] = {
    "Visible Achievement": "ENTJ",
    "Socially Aware": "ENFJ",
    "Traditional Family Life": "ISFJ",
    "Fairer Deal": "INFP",
    "Reward Me": "ESTP",
}
_MBTI_DEFAULT = "INTJ"

# ---------------------------------------------------------------------------
# Australian names per community
# ---------------------------------------------------------------------------

_NAMES_BY_COMMUNITY: dict[str, list[str]] = {
    "Leading Lifestyles": [
        "James Whitfield", "Sophie Hartley", "Edward Thornton", "Claire Beaumont",
        "Oliver Ashworth", "Victoria Langford", "Alexander Pemberton", "Natasha Clifton",
        "William Forsythe", "Charlotte Aldridge",
    ],
    "Metrotechs": [
        "Lachlan Kim", "Maya Nguyen", "Ethan Zhao", "Priya Sharma",
        "Jordan Walsh", "Chloe Park", "Riley Chen", "Aiden O'Brien",
        "Sienna Kowalski", "Hamish McAllister",
    ],
    "Aspirationals": [
        "Brendan Doyle", "Kylie Morrison", "Dylan Hawkins", "Stacey Connolly",
        "Trent Nolan", "Ashleigh Burke", "Corey Fletcher", "Melissa Papadopoulos",
        "Justin Carmichael", "Tracey Holland",
    ],
    "Hearth and Home": [
        "Gary Sullivan", "Sharon McPherson", "Trevor Hennessy", "Debbie Lawson",
        "Craig Patterson", "Karen Gillespie", "Mark Donovan", "Leanne Humphrey",
        "Darren Whitaker", "Julie-Ann Pearce",
    ],
    "Doing Fine": [
        "Barry Saunders", "Robyn Griffiths", "Wayne Chambers", "Sandra Hicks",
        "Phil Blackwood", "Dianne Stapleton", "Kevin Walters", "Cheryl Nugent",
        "Alan Fitzgerald", "Norma Canning",
    ],
    "Fair Go": [
        "Steve Malone", "Tanya McGrath", "Dave Butterworth", "Shazza Thompson",
        "Robbo Henderson", "Kerry Munroe", "Damo Carroll", "Lisa-Marie Gould",
        "Bluey Andrews", "Wendy Sloane",
    ],
}

# Fallback list if community is not recognised
_NAMES_FALLBACK: list[str] = [
    "Alex Turner", "Sam Riley", "Chris Taylor", "Pat Morgan",
    "Jamie Wallace", "Casey Norton", "Drew Lawson", "Blake Hurst",
    "Avery Stone", "Harper Quinn",
]

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _pick_name(community: str) -> str:
    """Pick a random Australian name from the community's name pool."""
    pool = _NAMES_BY_COMMUNITY.get(community, _NAMES_FALLBACK)
    return random.choice(pool)


def _slugify(name: str) -> str:
    """Convert 'First Last' → 'first_last'."""
    slug = name.lower()
    slug = re.sub(r"[^a-z0-9]+", "_", slug)
    slug = slug.strip("_")
    return slug


def _make_username(realname: str) -> str:
    """slugify(realname) + 4-digit random suffix."""
    return f"{_slugify(realname)}{random.randint(1000, 9999)}"


def _infer_age(persona: Persona) -> int:
    """
    Try persona.demographics.age first; else infer from raw_psychographics.age_skew.

    age_skew substrings → ranges:
      "young"    → randint(22, 34)
      "mid-life" → randint(35, 54)
      "older"    → randint(55, 70)
    """
    # Direct age from demographics
    if persona.demographics and persona.demographics.age is not None:
        return persona.demographics.age

    # Infer from raw_psychographics.age_skew
    age_skew: str = ""
    if persona.extra:
        raw_psycho = persona.extra.get("raw_psychographics") or {}
        age_skew = (raw_psycho.get("age_skew") or "").lower()

    if "young" in age_skew:
        return random.randint(22, 34)
    if "mid-life" in age_skew or "midlife" in age_skew:
        return random.randint(35, 54)
    if "older" in age_skew or "old" in age_skew:
        return random.randint(55, 70)

    # Default: mid-life if no information
    return random.randint(35, 54)


def _infer_mbti(persona: Persona) -> str:
    """Look up MBTI from the first value in persona.psychographics.values."""
    if persona.psychographics and persona.psychographics.values:
        first_value = persona.psychographics.values[0]
        return _MBTI_MAP.get(first_value, _MBTI_DEFAULT)
    return _MBTI_DEFAULT


def _make_bio(persona: Persona) -> str:
    """Build bio from community name + first 100 chars of backstory."""
    community = ""
    if persona.extra:
        community = persona.extra.get("community", "")
    backstory_snippet = (persona.backstory or "")[:100]
    if community and backstory_snippet:
        return f"{community} member. {backstory_snippet}"
    if community:
        return f"{community} member."
    return backstory_snippet


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def convert_to_oasis_profiles(personas: list[Persona]) -> list[dict]:
    """
    Convert a list of Helix Persona objects into OASIS Reddit profile dicts.

    Each output profile has the shape::

        {
            "realname": str,
            "username": str,
            "bio": str,
            "persona": str,   # persona.backstory verbatim
            "age": int,
            "gender": str,
            "mbti": str,
            "country": "Australia",
        }

    Args:
        personas: List of Persona objects from helix_sampler.

    Returns:
        List of OASIS Reddit profile dicts, one per persona.
    """
    profiles: list[dict] = []

    for persona in personas:
        community: str = ""
        if persona.extra:
            community = persona.extra.get("community", "")

        realname = _pick_name(community)
        username = _make_username(realname)
        age = _infer_age(persona)
        gender = random.choice(["male", "female"])
        mbti = _infer_mbti(persona)
        bio = _make_bio(persona)

        profile: dict = {
            "realname": realname,
            "username": username,
            "bio": bio,
            "persona": persona.backstory or "",
            "age": age,
            "gender": gender,
            "mbti": mbti,
            "country": "Australia",
        }
        profiles.append(profile)

    return profiles


def save_oasis_profiles(profiles: list[dict], path: str) -> None:
    """
    Serialise OASIS profiles to a JSON file.

    Args:
        profiles: List of OASIS Reddit profile dicts.
        path:     Absolute or relative file path to write.
    """
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(profiles, indent=2, ensure_ascii=False), encoding="utf-8")
