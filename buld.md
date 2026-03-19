# Fortaris

## What this is
A generalised AI population simulation platform. Users upload seed documents
(policy briefs, market research, news), a synthetic Australian population
reacts to them, and a ReportAgent synthesises findings. Powered by OASIS
(multi-agent simulation), Zep (graph memory), and Roy Morgan Helix Personas
(population sampling).

## Stack
- FastAPI + Python 3.11 (backend, port 8000)
- Vue 3 + Vite (frontend, port 3000)
- Zep Cloud (knowledge graph + agent memory)
- OASIS via camel-ai (multi-agent simulation engine)
- OpenAI API (gpt-5-mini for agents + graph builder, gpt-5.2 for ReportAgent)
- File-backed persistence (no database — state lives in backend/data/projects/)

## Commands
- `make dev` — start frontend + backend together
- `make backend` — uvicorn only
- `make frontend` — vite only
- `make setup` — install all dependencies
- `make test` — run pytest

## Project structure
backend/
  main.py                    # FastAPI app factory, routers, CORS, lifespan
  api/
    projects.py              # project CRUD
    simulations.py           # run, status, results
    reports.py               # report generation + streaming
  services/
    llm_client.py            # ALL OpenAI calls go here — never import openai elsewhere
    graph_builder.py         # seed doc → Zep knowledge graph
    helix_sampler.py         # helix_personas.json → weighted population sample
    profile_generator.py     # Helix persona → OASIS agent profile
    simulation_runner.py     # async OASIS orchestration
    report_agent.py          # ReportAgent, streams tokens via SSE
  models/
    simulation.py            # Pydantic schemas for all API shapes
    persona.py               # Helix persona types
  data/
    helix_personas.json      # Roy Morgan Helix — DO NOT MODIFY
    projects/                # runtime state, one folder per project_id
frontend/
  src/
    views/                   # Home, Project, Simulation, Report
    components/              # Shared UI components
    services/api.js          # All backend calls in one place — never use fetch() in components

## Critical architecture rule — llm_client.py
ALL OpenAI API calls must go through backend/services/llm_client.py.
No other file should ever import openai directly.
This keeps provider switching and A/B testing trivial.
llm_client.py exposes two async functions:
  - complete(system, user, model, json_mode) → str
  - stream(system, user, model) → AsyncGenerator[str]

## Key conventions
- All simulation work is async — use asyncio.gather for parallel agent calls
- Never block the event loop — wrap any sync OASIS calls in run_in_executor
- Pydantic models for every request and response shape — no raw dicts in routes
- SSE (Server-Sent Events) for simulation progress and report streaming
- project_id → simulation_id → report_id is the core lifecycle
- Helix population_pct weights must be respected in all sampling
- llm_persona_prompt from helix_personas.json is the agent system prompt verbatim
- Fail loudly on missing env vars at startup, not at runtime
- Semaphore of 20 on all LLM calls — never fire all agents simultaneously

## Environment variables (see .env.example)
OPENAI_API_KEY=
ZEP_API_KEY=
AGENT_MODEL=gpt-5-mini
REPORT_MODEL=gpt-5.2
DEFAULT_POPULATION_SIZE=500
MAX_SIMULATION_ROUNDS=10
CORS_ORIGINS=http://localhost:3000

## What we are NOT using
- Anthropic / Claude API (switched to OpenAI)
- MiroFish (too opinionated, wrong licence)
- Flask (synchronous, wrong for async simulation workload)
- Any SQL database
- TypeScript on the frontend
```

---

## Session 1 — Project scaffold
```
Read CLAUDE.md before doing anything else.

Create the complete project scaffold:

1. Makefile with targets:
   - setup: pip install -r backend/requirements.txt && cd frontend && npm install
   - dev: run uvicorn and vite concurrently
   - backend: uvicorn backend.main:app --reload --port 8000
   - frontend: cd frontend && npm run dev
   - test: cd backend && pytest
   - clean: remove __pycache__, .pytest_cache, dist

2. backend/requirements.txt:
   fastapi, uvicorn[standard], pydantic, pydantic-settings,
   python-dotenv, openai, zep-cloud, httpx, python-multipart,
   pytest, pytest-asyncio, camel-ai[oasis]

3. frontend/package.json:
   vue 3, vite, vue-router, @vitejs/plugin-vue

4. .env.example with every variable from CLAUDE.md

5. .gitignore covering Python, Node, .env, data/projects/

6. backend/main.py — FastAPI app factory with:
   - lifespan handler that validates OPENAI_API_KEY, ZEP_API_KEY,
     AGENT_MODEL, REPORT_MODEL on startup — log clearly which are
     missing and exit if any are absent
   - CORS configured from CORS_ORIGINS env var
   - Router registration for /api/projects, /api/simulations, /api/reports
   - /health endpoint returning:
     { status, version, models: { agent, report }, env_vars_present: bool }
     Never return key values — only confirm presence

7. backend/models/persona.py — Pydantic models matching helix_personas.json exactly:
   Demographics, Psychographics, Persona, Community, HelixData
   All fields optional where the JSON may omit them

8. backend/models/simulation.py — Pydantic models for:
   ProjectCreate (name, seed_text)
   Project (id, name, status, created_at, graph_id)
   SimulationConfig (population_size=500, rounds=10, seed_text)
   SimulationRun (id, project_id, status, config, created_at)
   SimulationStatus (simulation_id, round_current, round_total,
                     agents_complete, agents_total, status, message)
   SimulationResult (simulation_id, rounds, community_breakdown, raw_responses)
   ReportRequest (simulation_id)
   ReportChunk (chunk, done)

After creating all files, verify the app starts cleanly with make backend
and returns a valid JSON response from GET /health.
```

---

## Session 2 — LLM client + Helix sampler
```
Read CLAUDE.md. We are building the two foundational services.
Both must be complete and tested before we move on.

PART 1 — backend/services/llm_client.py

This is the ONLY file in the project that imports openai.
Implement it with:

async def complete(
    system: str,
    user: str,
    model: str | None = None,  # falls back to AGENT_MODEL env var
    json_mode: bool = False
) -> str:
    - Calls OpenAI chat completions
    - If json_mode=True, sets response_format={"type": "json_object"}
      and validates the response parses as JSON before returning
    - Uses AGENT_MODEL from env if model not specified
    - Raises a clear LLMError (custom exception) on API errors,
      rate limit errors, and JSON parse failures
    - Logs model used, approximate token count, and latency at DEBUG level

async def stream(
    system: str,
    user: str,
    model: str | None = None
) -> AsyncGenerator[str, None]:
    - Streams chat completion tokens
    - Uses REPORT_MODEL from env if model not specified
    - Yields each text delta as it arrives

class LLMError(Exception): pass

PART 2 — backend/services/helix_sampler.py

Load backend/data/helix_personas.json once at import using
functools.lru_cache.

Implement:

def weighted_sample(n: int) -> list[Persona]:
    - Samples n personas proportionally to population_pct
    - Uses random.choices with weights
    - For n >= 50, guarantees all 6 communities are represented
      by sampling at least 1 from each community first, then
      filling the remainder proportionally
    - Returns list of Pydantic Persona objects

def get_community_breakdown(personas: list[Persona]) -> dict:
    - Returns {community_name: {count: int, pct: float}} 
    - Used for validation and frontend display

def get_persona_by_id(persona_id: str) -> Persona | None

Then write backend/tests/test_helix_sampler.py verifying:
- Sample of 500 has each community within 5% of its population_pct
- All 6 communities present in any sample >= 50
- community_breakdown percentages sum to 100 ± 0.5
- weighted_sample(1) returns exactly one persona
- get_persona_by_id returns None for unknown id

Run pytest and fix all failures before finishing.
```

---

## Session 3 — Graph builder
```
Read CLAUDE.md. We are building the graph builder — Step 1 of the
simulation pipeline. This is the service that turns a raw seed
document into a structured simulation world.

Create backend/services/graph_builder.py:

The function signature:
async def build_graph(seed_text: str, project_id: str) -> GraphResult

Steps inside build_graph:
1. Call llm_client.complete() with json_mode=True using AGENT_MODEL
   (gpt-5-mini). System prompt must instruct the model to return ONLY
   valid JSON with no preamble. Extract:
   {
     "entities": [{"name": str, "type": str, "description": str}],
     "relationships": [{"from": str, "to": str, "relationship": str}],
     "scenario_summary": str,  // 2-3 sentence plain English summary
     "simulation_axes": [str]  // 3-5 dimensions agents may differ on
                               // e.g. "cost vs environment tradeoff"
   }

2. Store the extracted graph in Zep under project_id as a memory
   collection. Save entities as facts, scenario_summary as a document.

3. Return a GraphResult Pydantic model:
   GraphResult(
     project_id, entities, relationships,
     scenario_summary, simulation_axes, zep_graph_id
   )

4. Save GraphResult as JSON to
   backend/data/projects/{project_id}/graph.json

Add the projects router — backend/api/projects.py:

POST /api/projects
  - Accepts ProjectCreate(name, seed_text)
  - Generates project_id = str(uuid4())
  - Creates backend/data/projects/{project_id}/ directory
  - Calls build_graph(seed_text, project_id)
  - Saves project metadata to projects/{project_id}/project.json
  - Returns Project with status="graph_ready"

GET /api/projects/{project_id}
  - Reads project.json and graph.json
  - Returns Project with embedded GraphResult

Write backend/tests/test_graph_builder.py:
- Mock llm_client.complete to return a valid JSON string
- Mock Zep client
- Verify GraphResult is correctly populated
- Verify graph.json is written to the correct path
- Verify that invalid JSON from the LLM raises LLMError

Run pytest. Fix all failures.
```

---

## Session 4 — Profile generator + simulation runner
```
Read CLAUDE.md. We are building the OASIS integration — the core
simulation engine. This is the most complex session.

PART 1 — backend/services/profile_generator.py

async def generate_profile(persona: Persona) -> OASISProfile:

OASISProfile is a Pydantic model:
  agent_id: str          # persona.id + "-" + uuid4()[:8]
  system_prompt: str     # persona.llm_persona_prompt VERBATIM — do not
                         # summarise, rewrite, or truncate it
  persona_id: str
  persona_name: str
  community: str
  progressiveness: str
  spending_level: str
  population_weight: float  # persona.population_pct

PART 2 — backend/services/simulation_runner.py

The main function:
async def run_simulation(
    config: SimulationConfig,
    project_id: str,
    simulation_id: str,
    status_callback: Callable[[SimulationStatus], Awaitable[None]]
) -> SimulationResult

Steps:
1. Load GraphResult from projects/{project_id}/graph.json
2. Call helix_sampler.weighted_sample(config.population_size)
3. Convert each Persona → OASISProfile via profile_generator
4. Create a semaphore: asyncio.Semaphore(20)
5. For each round (1 to config.rounds):
   a. Build the round prompt:
      - scenario_summary from GraphResult
      - current world_state (summary of previous round responses,
        or just the scenario on round 1)
      - instruction: "Respond as your persona would to this situation.
        Be specific. 2-4 sentences."
   b. Call all agents concurrently via asyncio.gather, each call
      wrapped in the semaphore
   c. Each agent call uses llm_client.complete() with the agent's
      system_prompt and the round prompt
   d. After each round, summarise all responses into a new world_state
      using one additional llm_client.complete() call (gpt-5-mini)
   e. Call status_callback with current SimulationStatus
   f. Save round results to
      projects/{project_id}/{simulation_id}_round_{n}.json

6. Build SimulationResult:
   - All round data
   - community_breakdown from helix_sampler.get_community_breakdown
   - raw_responses per agent per round
7. Save to projects/{project_id}/{simulation_id}_result.json
8. Return SimulationResult

Add the simulations router — backend/api/simulations.py:

POST /api/simulations/run
  - Accepts SimulationConfig + project_id in request body
  - Generates simulation_id = str(uuid4())
  - Launches run_simulation as a background task (asyncio.create_task)
  - Returns SimulationRun immediately with status="running"

GET /api/simulations/{simulation_id}/status
  - Returns StreamingResponse with media_type="text/event-stream"
  - Reads status from projects/{project_id}/{simulation_id}_status.json
    (written by status_callback) and streams as SSE
  - Polls every 2 seconds until status="complete" or status="failed"
  - Final event: data: {"done": true}

The status_callback in run_simulation must write SimulationStatus
to projects/{project_id}/{simulation_id}_status.json after every round
so the SSE endpoint can read it.
```

---

## Session 5 — ReportAgent + frontend
```
Read CLAUDE.md. Final session — ReportAgent and the complete frontend.

PART 1 — backend/services/report_agent.py

async def generate_report(simulation_id: str, project_id: str) -> AsyncGenerator[str, None]:

1. Load SimulationResult from
   projects/{project_id}/{simulation_id}_result.json
2. Load GraphResult from projects/{project_id}/graph.json
3. Build a detailed system prompt for the ReportAgent:
   "You are a senior research analyst specialising in Australian
   consumer and public opinion research. You have been given the
   results of a simulation where {n} synthetic Australians, sampled
   to match the Roy Morgan Helix population distribution, responded
   to the following scenario across {rounds} rounds of interaction.
   Write a structured research report."
4. Build user prompt containing:
   - scenario_summary
   - simulation_axes
   - community_breakdown with response themes per community
   - notable divergences between communities
5. Call llm_client.stream() using REPORT_MODEL (gpt-5.2)
6. Yield each token chunk

Report must include these sections (instruct the model explicitly):
  ## Executive Summary
  ## Scenario Context
  ## Population Response by Helix Community
     (one subsection per community — Leading Lifestyles, Metrotechs,
      Aspirationals, Hearth and Home, Doing Fine, Fair Go)
  ## Key Themes
  ## Points of Divergence
  ## Confidence Assessment
  ## Recommended Actions

Add reports router — backend/api/reports.py:

POST /api/reports/generate
  - Accepts ReportRequest(simulation_id, project_id)
  - Returns StreamingResponse(media_type="text/event-stream")
  - Streams SSE events: data: {"chunk": "...", "done": false}
  - Final event: data: {"chunk": "", "done": true}

PART 2 — Vue 3 frontend

Four views with vue-router:

/ — HomeView
  - Text area: "Paste or describe your scenario"
  - Input: project name
  - Number inputs: population size (default 500), rounds (default 10)
  - Submit button → POST /api/projects → redirect to /project/:id

/project/:id — ProjectView
  - Show scenario_summary and simulation_axes from GraphResult
  - Show Helix community breakdown as a simple horizontal bar chart
    (plain CSS bars — no charting library)
  - "Run Simulation" button → POST /api/simulations/run
    → redirect to /simulation/:id

/simulation/:id — SimulationView
  - Connect to GET /api/simulations/:id/status SSE stream
  - Show: round progress (e.g. "Round 3 of 10")
  - Show: agents complete this round (e.g. "487 / 500")
  - Show: one-line status message
  - Six community sentiment cards updating each round
    (community name + latest world_state excerpt)
  - When done: "View Report" button → /report/:id

/report/:id — ReportView
  - Connect to POST /api/reports/generate SSE stream
  - Stream report text into the page as it arrives
    (render markdown — use a lightweight md parser or just <pre>)
  - Community breakdown bar chart (same style as ProjectView)
  - "Download Report" button → save rendered text as .txt

frontend/src/services/api.js:
  All fetch() calls live here only. Export named functions:
  createProject(name, seedText, populationSize, rounds)
  getProject(projectId)
  runSimulation(projectId, config)
  streamSimulationStatus(simulationId, onStatus, onDone)
  streamReport(simulationId, projectId, onChunk, onDone)

Styling:
  - No CSS framework
  - Scoped styles per component
  - Design feel: clean research tool, not a consumer app
  - Neutral palette: white background, dark text, one accent colour
  - Monospace font for report output