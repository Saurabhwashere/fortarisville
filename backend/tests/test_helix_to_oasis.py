"""
Tests for backend/services/helix_to_oasis.py.

Exercises all 6 Helix communities and verifies:
  - valid profile structure
  - persona field equals persona.backstory exactly
  - country is always "Australia"
  - output is valid JSON (via save_oasis_profiles round-trip)
"""

import json
import tempfile
from pathlib import Path

import pytest

from backend.services.helix_sampler import weighted_sample, get_persona_by_id
from backend.services.helix_to_oasis import (
    convert_to_oasis_profiles,
    save_oasis_profiles,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_COMMUNITIES = [
    "Leading Lifestyles",
    "Metrotechs",
    "Aspirationals",
    "Hearth and Home",
    "Doing Fine",
    "Fair Go",
]

_REQUIRED_KEYS = {"realname", "username", "bio", "persona", "age", "gender", "mbti", "country"}


def _sample_all_communities(n_per_community: int = 2):
    """Return a small list of personas guaranteed to cover all 6 communities."""
    # Use a large sample to guarantee all 6 communities appear.
    personas = weighted_sample(max(50, n_per_community * 6))
    return personas


# ---------------------------------------------------------------------------
# Tests: profile shape
# ---------------------------------------------------------------------------


def test_convert_returns_same_count_as_input():
    """convert_to_oasis_profiles returns one profile per persona."""
    personas = weighted_sample(10)
    profiles = convert_to_oasis_profiles(personas)
    assert len(profiles) == len(personas)


def test_all_required_keys_present():
    """Every profile dict contains all required keys."""
    personas = weighted_sample(20)
    profiles = convert_to_oasis_profiles(personas)
    for i, profile in enumerate(profiles):
        missing = _REQUIRED_KEYS - set(profile.keys())
        assert not missing, f"Profile {i} is missing keys: {missing}"


def test_country_is_always_australia():
    """country must be 'Australia' for every profile."""
    personas = _sample_all_communities()
    profiles = convert_to_oasis_profiles(personas)
    for i, profile in enumerate(profiles):
        assert profile["country"] == "Australia", (
            f"Profile {i} has country={profile['country']!r}, expected 'Australia'"
        )


def test_persona_field_equals_backstory_verbatim():
    """The 'persona' field must equal persona.backstory exactly (no truncation)."""
    personas = weighted_sample(30)
    profiles = convert_to_oasis_profiles(personas)
    for i, (persona, profile) in enumerate(zip(personas, profiles)):
        expected = persona.backstory or ""
        assert profile["persona"] == expected, (
            f"Profile {i}: persona field mismatch.\n"
            f"Expected: {expected!r}\n"
            f"Got:      {profile['persona']!r}"
        )


def test_age_is_positive_integer():
    """age must be an integer > 0."""
    personas = weighted_sample(20)
    profiles = convert_to_oasis_profiles(personas)
    for i, profile in enumerate(profiles):
        assert isinstance(profile["age"], int), f"Profile {i}: age is not int"
        assert profile["age"] > 0, f"Profile {i}: age <= 0"


def test_gender_is_male_or_female():
    """gender must be 'male' or 'female'."""
    personas = weighted_sample(20)
    profiles = convert_to_oasis_profiles(personas)
    for i, profile in enumerate(profiles):
        assert profile["gender"] in ("male", "female"), (
            f"Profile {i}: invalid gender={profile['gender']!r}"
        )


def test_mbti_is_string():
    """mbti must be a non-empty string."""
    personas = weighted_sample(20)
    profiles = convert_to_oasis_profiles(personas)
    for i, profile in enumerate(profiles):
        assert isinstance(profile["mbti"], str) and profile["mbti"], (
            f"Profile {i}: mbti is empty or not a string"
        )


def test_username_contains_no_spaces():
    """username must not contain spaces."""
    personas = weighted_sample(20)
    profiles = convert_to_oasis_profiles(personas)
    for i, profile in enumerate(profiles):
        assert " " not in profile["username"], (
            f"Profile {i}: username contains spaces: {profile['username']!r}"
        )


def test_realname_is_nonempty_string():
    """realname must be a non-empty string."""
    personas = weighted_sample(20)
    profiles = convert_to_oasis_profiles(personas)
    for i, profile in enumerate(profiles):
        assert isinstance(profile["realname"], str) and profile["realname"], (
            f"Profile {i}: realname is empty"
        )


# ---------------------------------------------------------------------------
# Tests: all 6 communities produce valid profiles
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("community", _COMMUNITIES)
def test_community_produces_valid_profiles(community):
    """
    For each of the 6 Helix communities, at least one persona from that
    community should produce a valid profile when converted.
    """
    # Sample broadly enough to get this community.
    personas = weighted_sample(100)
    community_personas = [
        p for p in personas if p.extra and p.extra.get("community") == community
    ]
    assert community_personas, f"No personas found for community '{community}'"

    # Take a few from this community.
    subset = community_personas[:3]
    profiles = convert_to_oasis_profiles(subset)

    assert len(profiles) == len(subset)
    for profile in profiles:
        missing = _REQUIRED_KEYS - set(profile.keys())
        assert not missing, f"Community '{community}' profile missing keys: {missing}"
        assert profile["country"] == "Australia"
        assert isinstance(profile["age"], int) and profile["age"] > 0


# ---------------------------------------------------------------------------
# Tests: save_oasis_profiles produces valid JSON
# ---------------------------------------------------------------------------


def test_save_oasis_profiles_roundtrip():
    """Profiles written by save_oasis_profiles can be loaded back as valid JSON."""
    personas = weighted_sample(10)
    profiles = convert_to_oasis_profiles(personas)

    with tempfile.TemporaryDirectory() as tmpdir:
        path = str(Path(tmpdir) / "oasis_profiles.json")
        save_oasis_profiles(profiles, path)

        # Verify the file is valid JSON
        with open(path, encoding="utf-8") as fh:
            loaded = json.load(fh)

    assert isinstance(loaded, list)
    assert len(loaded) == len(profiles)


def test_save_oasis_profiles_data_intact():
    """After a save/load round-trip, all profile data is preserved."""
    personas = weighted_sample(5)
    profiles = convert_to_oasis_profiles(personas)

    with tempfile.TemporaryDirectory() as tmpdir:
        path = str(Path(tmpdir) / "profiles.json")
        save_oasis_profiles(profiles, path)
        with open(path, encoding="utf-8") as fh:
            loaded = json.load(fh)

    for original, restored in zip(profiles, loaded):
        assert original["persona"] == restored["persona"]
        assert original["country"] == restored["country"]
        assert original["age"] == restored["age"]


def test_save_oasis_profiles_creates_parent_dirs():
    """save_oasis_profiles creates any missing parent directories."""
    personas = weighted_sample(3)
    profiles = convert_to_oasis_profiles(personas)

    with tempfile.TemporaryDirectory() as tmpdir:
        nested_path = str(Path(tmpdir) / "subdir" / "nested" / "profiles.json")
        save_oasis_profiles(profiles, nested_path)
        assert Path(nested_path).exists()


# ---------------------------------------------------------------------------
# Tests: known persona (Bluechip, id=101)
# ---------------------------------------------------------------------------


def test_known_persona_backstory_preserved():
    """The Bluechip persona's backstory must survive verbatim into the profile."""
    persona = get_persona_by_id("101")
    assert persona is not None, "Persona 101 (Bluechip) not found in helix data"

    profiles = convert_to_oasis_profiles([persona])
    assert len(profiles) == 1
    assert profiles[0]["persona"] == persona.backstory
    assert profiles[0]["country"] == "Australia"
