from typing import Optional, List, Dict, Any
from pydantic import BaseModel


class Demographics(BaseModel):
    age: Optional[int] = None
    gender: Optional[str] = None
    ethnicity: Optional[str] = None
    education: Optional[str] = None
    occupation: Optional[str] = None
    income_bracket: Optional[str] = None
    location: Optional[str] = None
    household_size: Optional[int] = None
    marital_status: Optional[str] = None


class Psychographics(BaseModel):
    values: Optional[List[str]] = None
    interests: Optional[List[str]] = None
    lifestyle: Optional[str] = None
    personality_traits: Optional[List[str]] = None
    political_leaning: Optional[str] = None
    religion: Optional[str] = None
    media_consumption: Optional[List[str]] = None
    social_attitudes: Optional[Dict[str, Any]] = None


class Persona(BaseModel):
    id: Optional[str] = None
    name: Optional[str] = None
    demographics: Optional[Demographics] = None
    psychographics: Optional[Psychographics] = None
    backstory: Optional[str] = None
    communication_style: Optional[str] = None
    core_beliefs: Optional[List[str]] = None
    fears: Optional[List[str]] = None
    goals: Optional[List[str]] = None
    extra: Optional[Dict[str, Any]] = None


class Community(BaseModel):
    id: Optional[str] = None
    name: Optional[str] = None
    description: Optional[str] = None
    members: Optional[List[Persona]] = None
    shared_values: Optional[List[str]] = None
    size: Optional[int] = None
    cohesion_score: Optional[float] = None
    extra: Optional[Dict[str, Any]] = None


class HelixData(BaseModel):
    """Container for Helix-structured societal data used to seed persona generation."""

    version: Optional[str] = None
    source: Optional[str] = None
    communities: Optional[List[Community]] = None
    demographic_breakdown: Optional[Dict[str, Any]] = None
    psychographic_segments: Optional[Dict[str, Any]] = None
    raw: Optional[Dict[str, Any]] = None
