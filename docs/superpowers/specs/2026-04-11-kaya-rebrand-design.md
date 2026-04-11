# Kaya — Rebrand & Internal Decision Sandbox Design

**Date:** 2026-04-11
**Status:** Approved

---

## Overview

Rename the product from **Fortaris** to **Kaya** and pivot the framing from an Australian consumer market research simulation platform to an **internal employee hypothesis testing sandbox**. The core simulation engine, architecture, and routing are unchanged. The changes are: branding, copy, home page layout, persona data model, and report structure.

---

## 1. Branding & Naming

| Current | Kaya |
|---|---|
| "Fortaris" (brand, nav, title) | "Kaya" |
| "Population Simulation" (nav tag) | "Employee Intelligence" |
| "Synthetic Consumer Intelligence" (home headline) | "Test decisions before you make them" |
| "Powered by 28 calibrated Helix segments · SSR-validated methodology" | "Simulate how your workforce thinks — before you announce anything" |
| Social Simulation | Decision Test |
| Agent Survey | Pulse Survey |
| A/B Compare | Message Compare |
| Opinion Cascade | Opinion Cascade (keep as-is) |
| Quick Scan | Quick Test |
| Validation Mode | **Removed** |

The nav retains 4 links: Quick Test, Survey, Compare, Cascade. Validate link removed.

Files to update:
- `frontend/src/App.vue` — brand name, tag, nav links
- `frontend/src/views/HomeView.vue` — full restructure (see Section 3)
- All other views — update any references to "Fortaris", "consumer", "Helix", "Australian", "population simulation"

---

## 2. Persona Model

Replace `backend/data/helix_personas.json` with `backend/data/employee_personas.json` using the **same JSON schema** so the simulation engine (`helix_sampler.py`, `profile_generator.py`) works without code changes.

### Role axis (5 segments)
- `individual_contributor`
- `senior_lead_ic`
- `manager`
- `senior_manager_director`
- `executive`

### Psychology axis (5 archetypes)
- `pragmatist` — "Show me the business case"
- `skeptic` — "This will create more problems than it solves"
- `advocate` — "I've been wanting this for a long time"
- `loyalist` — "I trust leadership to get this right"
- `burnout_risk` — "One more change I didn't ask for"

### Combined personas: 25 total (5 roles × 5 psychologies)

Each persona entry has:
- `id` — e.g. `"manager_skeptic"`
- `name` — e.g. `"The Skeptical Manager"`
- `community` — role group name (used for segment card grouping in UI)
- `population_pct` — weighted distribution (executives rarer, ICs most common)
- `progressiveness` — maps to openness to change (advocate=high, skeptic=low, etc.)
- `spending_level` — repurposed as `influence_level` (execs=high, ICs=low)
- `llm_persona_prompt` — full system prompt written from that persona's POV

### Population weights (approximate)
| Role | % |
|---|---|
| Individual Contributor | 35% |
| Senior / Lead IC | 25% |
| Manager | 20% |
| Senior Manager / Director | 12% |
| Executive | 8% |

Psychology distribution is roughly uniform within each role (20% each), with slight overrepresentation of pragmatists (25%) and underrepresentation of pure advocates (15%) to reflect realistic workforce skepticism.

---

## 3. Home Page Restructure

**New layout (replaces current HomeView.vue entirely):**

```
[header]
  h1: "Test decisions before you make them"
  p:  "Simulate how your workforce thinks — before you announce anything"

[decision-prompt strip]  ← primary entry point, replaces Quick Scan strip
  label: "What are you thinking about changing?"
  [text input — single line]  [→ button: "Quick Test"]
  hint: "e.g. 4-day work week · return to office · new bonus structure · team restructure"
  (on submit: route to /quick-test with query pre-filled)

[mode tiles — 2×2 grid]
  Decision Test     icon:◈   color:#4a90d9
    "Full simulation. See how every segment of your workforce reacts,
     what they'll say, and where the friction will come from."
    features: 500 agents · Multi-round · Segment breakdown
    cta: "Run Decision Test →"

  Pulse Survey      icon:◉   color:var(--accent)
    "Structured questions across role segments. Get scored responses
     with representative quotes in minutes."
    features: 25 segments · AI-targeted · Live feed
    cta: "Start Pulse Survey →"

  Message Compare   icon:↔   color:#4caf7d
    "Test two framings of the same change side by side. See which lands
     better and exactly where each segment diverges."
    features: Side-by-side scoring · Segment divergence map
    cta: "Compare →"

  Opinion Cascade   icon:📈  color:#7b6fda
    "Model how sentiment shifts as you roll out the change in phases.
     Inject events — comms campaigns, manager briefings, town halls."
    features: Up to 3 phases · Event injection · Time-series chart
    cta: "Model cascade →"

[no validate strip]
```

The decision-prompt strip input on submit calls `router.push({ name: 'quicktest', query: { q: inputValue } })`. The Quick Test view reads `route.query.q` and pre-fills its input.

---

## 4. Output & Report Reframing

### Simulation view
Segment cards replace "Helix community" cards. One card per role group (Individual Contributor, Senior IC, Manager, Senior Manager/Director, Executive). Each shows: prevailing reaction label + 1–2 sentence excerpt from that round's world state.

### Report sections

| Current | Kaya |
|---|---|
| Executive Summary | Decision Readout |
| Scenario Context | What We Tested |
| Population Response by Helix Community | How Each Group Responds |
| Key Themes | What They Care About |
| Points of Divergence | Where You'll Face Pushback |
| Confidence Assessment | How Confident Should You Be |
| Recommended Actions | What to Do Before You Announce |

### ReportAgent system prompt (replace in `backend/services/report_agent.py`)

```
You are a senior organisational psychologist and change management specialist.
You are helping a leadership team anticipate how their employees will react to
a major decision or policy change. You have been given the results of a
simulation where {n} synthetic employees — sampled across role levels and
psychological profiles — responded to the following scenario across {rounds}
rounds of interaction. Write a structured decision readout.
```

### Download filename
`kaya-decision-test-<YYYY-MM-DD>.txt`

---

## 5. Files Changed

### Frontend
| File | Change |
|---|---|
| `App.vue` | Brand name → Kaya, tag → Employee Intelligence, nav links renamed, Validate removed |
| `views/HomeView.vue` | Full rewrite — new layout per Section 3 |
| `views/QuickScanView.vue` → rename to `QuickTestView.vue` | Accept `?q=` query param, update all copy |
| `views/SocialView.vue` → rename to `DecisionTestView.vue` | Update copy |
| `views/WizardView.vue` | Update copy (Pulse Survey) |
| `views/CompareView.vue` | Update copy (Message Compare) |
| `views/CascadeView.vue` | Update copy |
| `views/ValidationView.vue` | **Delete** |
| `router/index.js` | Update route names/paths: `/quick-scan` → `/quick-test`, `/social` → `/decision-test`, remove `/validate` |

### Backend
| File | Change |
|---|---|
| `backend/data/helix_personas.json` | Keep in place; add new `employee_personas.json` alongside it |
| `backend/services/helix_sampler.py` | Load `employee_personas.json` instead of `helix_personas.json` |
| `backend/services/report_agent.py` | Update system prompt per Section 4 |
| `backend/main.py` | Update any "Fortaris" / "consumer" / "Helix" strings in logs/comments |

### Data
- Create `backend/data/employee_personas.json` — 25 persona entries using the existing Helix schema

---

## 6. What Does NOT Change

- Simulation engine (`simulation_runner.py`, `profile_generator.py`, `graph_builder.py`)
- All API routes (`/api/projects`, `/api/simulations`, `/api/reports`)
- All Pydantic models (`simulation.py`, `persona.py`)
- File-backed persistence structure (`backend/data/projects/`)
- SSE streaming pattern
- Vue Router structure (paths change, pattern stays the same)
- CSS design system (colors, variables, layout primitives)

---

## 7. Success Criteria

- Brand name "Fortaris" does not appear anywhere in the running app
- Home page decision-prompt strip accepts text and routes to Quick Test with it pre-filled
- All 4 mode tiles use Kaya naming and workplace-framing copy
- Validation route returns 404 (removed)
- Simulation runs end-to-end using `employee_personas.json`
- Report uses new section headings and organisational psychologist system prompt
- Downloaded report filename begins with `kaya-decision-test-`
