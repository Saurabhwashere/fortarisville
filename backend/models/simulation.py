from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
import uuid


class ProjectCreate(BaseModel):
    name: str
    seed_text: str
    population_size: int = 500
    rounds: int = 10


class Project(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    status: str = "pending"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    graph_id: Optional[str] = None
    graph: Optional[Any] = None  # GraphResult embedded; typed as Any to avoid forward-ref issues
    population_size: int = 500
    rounds: int = 10


class CommunityScore(BaseModel):
    """SSR-derived quantitative score for a single Helix community."""

    mean: float
    std_dev: float
    pct_positive: float   # % of responses scoring >= 3.5
    pct_negative: float   # % of responses scoring < 2.5
    count: int


class SimulationConfig(BaseModel):
    population_size: int = 500
    rounds: int = 10
    seed_text: str
    # "social" = OASIS Reddit simulation only
    # "survey" = structured survey with SSR scoring only
    # "full"   = run both concurrently and merge (default)
    simulation_mode: str = "full"
    demo_mode: bool = False  # if True: cap to 50 agents × 3 rounds for live demos


class SimulationRun(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str
    status: str = "pending"
    config: SimulationConfig
    created_at: datetime = Field(default_factory=datetime.utcnow)


class SimulationStatus(BaseModel):
    simulation_id: str
    round_current: int
    round_total: int
    agents_complete: int
    agents_total: int
    status: str
    message: Optional[str] = None
    community_sentiment: Optional[dict[str, str]] = None  # {community_name: excerpt}
    active_nodes: List[str] = []  # slugified entity ids mentioned in this round's posts


class SimulationResult(BaseModel):
    simulation_id: str
    rounds: List[Dict[str, Any]]
    community_breakdown: Dict[str, Any]
    raw_responses: List[Dict[str, Any]]
    community_scores: Optional[Dict[str, Any]] = None  # CommunityScore dicts keyed by community
    simulation_mode: str = "social"


class ReportRequest(BaseModel):
    simulation_id: str
    project_id: str


class ReportChunk(BaseModel):
    chunk: str
    done: bool


class GraphResult(BaseModel):
    project_id: str
    entities: list[dict]
    relationships: list[dict]
    scenario_summary: str
    simulation_axes: list[str]
    zep_graph_id: str | None = None


class OASISProfile(BaseModel):
    agent_id: str          # persona.id + "-" + uuid4()[:8]
    system_prompt: str     # persona.llm_persona_prompt VERBATIM
    persona_id: str
    persona_name: str
    community: str
    progressiveness: str
    spending_level: str
    population_weight: float  # persona.population_pct
