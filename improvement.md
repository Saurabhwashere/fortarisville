 Fortarisville — UI/UX Redesign Plan                                                                                                                                                                                                           
                                                        
 Product Hub + Agent Survey Refresh + A/B Compare + Platform-Wide "Chalk & Signal" Theme

 ---
 Context

 The product now has two distinct simulation modes: Social Simulation (OASIS multi-round agents) and Agent Survey (direct per-segment structured simulation). The home page currently shows only the project creation form for social
 simulation. We need:

 1. A platform-wide theme migration from the current dark navy/blue scheme to the Chalk & Signal design system (the fortaris theme)
 2. A product hub landing page that lets users choose between the two modes
 3. The Agent Survey wizard refreshed to match the fortaris UI exactly (warm neutrals, orange accent, inline editing, AI recommendation banner, expandable results cards)
 4. A new A/B Compare flow (/compare) that runs two scenario framings in parallel and shows divergence results

 All fortaris code must be copied/ported into fortarisville — never imported from ../fortaris/.

 ---
 Part 0 — Chalk & Signal Design System (Platform-Wide)

 What is "Chalk & Signal"

 "Chalk & Signal" is the user's name for the fortaris design aesthetic, defined by two opposing forces:
 - Chalk: warm off-white backgrounds, cream surfaces, soft neutral borders — like high-quality paper
 - Signal: bold burnt orange accent (#e85d26) that commands attention against the neutral base

 This replaces the current fortarisville scheme (dark navy #1a1a2e + corporate blue #4a90d9) across all views.

 Design Token Migration

 ┌─────────────────┬─────────────────────────┬──────────────────────┐
 │      Token      │ Current (fortarisville) │ New (Chalk & Signal) │
 ├─────────────────┼─────────────────────────┼──────────────────────┤
 │ Page background │ #ffffff / #fafbfc       │ #fafaf7              │
 ├─────────────────┼─────────────────────────┼──────────────────────┤
 │ Surface/card bg │ #fafbfc                 │ #ffffff              │
 ├─────────────────┼─────────────────────────┼──────────────────────┤
 │ Secondary bg    │ #f0f4f8                 │ #f5f3ee              │
 ├─────────────────┼─────────────────────────┼──────────────────────┤
 │ Tertiary bg     │ —                       │ #eeeae3              │
 ├─────────────────┼─────────────────────────┼──────────────────────┤
 │ Primary text    │ #1a1a2e                 │ #1a1916              │
 ├─────────────────┼─────────────────────────┼──────────────────────┤
 │ Secondary text  │ #556677                 │ #6b6860              │
 ├─────────────────┼─────────────────────────┼──────────────────────┤
 │ Muted text      │ #778899                 │ #9e9b94              │
 ├─────────────────┼─────────────────────────┼──────────────────────┤
 │ Border          │ #e0e6ef                 │ #e2ddd6              │
 ├─────────────────┼─────────────────────────┼──────────────────────┤
 │ Border 2        │ #c8d4e0                 │ #ccc8bf              │
 ├─────────────────┼─────────────────────────┼──────────────────────┤
 │ Accent / CTA    │ #4a90d9 (blue)          │ #e85d26 (orange)     │
 ├─────────────────┼─────────────────────────┼──────────────────────┤
 │ Accent hover    │ —                       │ #c44d1e              │
 ├─────────────────┼─────────────────────────┼──────────────────────┤
 │ Accent bg       │ #f0f6ff                 │ #fff3ee              │
 ├─────────────────┼─────────────────────────┼──────────────────────┤
 │ Success         │ #27ae60                 │ #2d7a4a              │
 ├─────────────────┼─────────────────────────┼──────────────────────┤
 │ Success bg      │ #e6f9ef                 │ #edf7f1              │
 ├─────────────────┼─────────────────────────┼──────────────────────┤
 │ Warning         │ #e67e22                 │ #9a6800              │
 ├─────────────────┼─────────────────────────┼──────────────────────┤
 │ Error           │ #c0392b                 │ #b83030              │
 ├─────────────────┼─────────────────────────┼──────────────────────┤
 │ Nav background  │ #1a1a2e (dark)          │ #1a1916 (warm dark)  │
 ├─────────────────┼─────────────────────────┼──────────────────────┤
 │ Nav accent line │ #4a90d9                 │ #e85d26              │
 └─────────────────┴─────────────────────────┴──────────────────────┘

 Typography Migration

 ┌──────────────────────┬─────────────────┬───────────────────────────────────┐
 │       Element        │     Current     │                New                │
 ├──────────────────────┼─────────────────┼───────────────────────────────────┤
 │ Body font            │ System UI stack │ 'DM Sans', system-ui              │
 ├──────────────────────┼─────────────────┼───────────────────────────────────┤
 │ Display/stat numbers │ System UI       │ 'Instrument Serif' (italic)       │
 ├──────────────────────┼─────────────────┼───────────────────────────────────┤
 │ Monospace            │ 'Courier New'   │ 'DM Mono'                         │
 ├──────────────────────┼─────────────────┼───────────────────────────────────┤
 │ Button/label case    │ Mixed           │ Uppercase labels, 0.05em tracking │
 └──────────────────────┴─────────────────┴───────────────────────────────────┘

 Add to frontend/index.html:
 <link href="https://fonts.googleapis.com/css2?family=DM+Sans:ital,wght@0,400;0,500;0,600;0,700;1,400&family=DM+Mono:wght@400;500&family=Instrument+Serif:ital@1&display=swap" rel="stylesheet">

 Global CSS Variables

 Create frontend/src/assets/chalk-signal.css — imported once in main.js:

 :root {
   --bg:        #fafaf7;
   --bg2:       #f5f3ee;
   --bg3:       #eeeae3;
   --surface:   #ffffff;
   --border:    #e2ddd6;
   --border2:   #ccc8bf;
   --text:      #1a1916;
   --text2:     #6b6860;
   --text3:     #9e9b94;
   --accent:    #e85d26;
   --accent2:   #c44d1e;
   --accent-bg: #fff3ee;
   --accent-bd: #f5c4a8;
   --green:     #2d7a4a;
   --green-bg:  #edf7f1;
   --green-bd:  #a8d8bc;
   --amber:     #9a6800;
   --amber-bg:  #fef9ec;
   --red:       #b83030;
   --red-bg:    #fdf0f0;
   --nav-bg:    #1a1916;
   --radius:    10px;
   --radius-lg: 14px;
   --shadow:    0 2px 12px rgba(0,0,0,0.06);
   font-family: 'DM Sans', system-ui, -apple-system, sans-serif;
 }

 Per-View Theme Changes

 App.vue (nav):
 - background: var(--nav-bg) (stays dark, warm dark instead of cold navy)
 - border-bottom: 2px solid var(--accent) (orange instead of blue)
 - Brand link hover: var(--accent)
 - Active nav link: background: rgba(232, 93, 38, 0.15) (orange tint vs blue)

 HomeView.vue: Full rewrite (see Part 1) — uses chalk bg, orange CTAs

 SocialView.vue (extracted project creation form):
 - Form card on var(--surface) with var(--border) border
 - Input focus ring: var(--accent) (orange)
 - Primary button: var(--accent) background
 - Spinner: var(--accent)
 - Error states: var(--red) / var(--red-bg)

 ProjectView.vue:
 - Section headings: var(--text) with uppercase label style
 - Community bars: keep existing Helix segment colors (they are semantic, not theme)
 - "Run Simulation" button: var(--accent)
 - Status badge: use var(--green) / var(--amber) / var(--red) tokens

 SimulationView.vue:
 - Progress bar: var(--accent) running → var(--green) complete
 - Community sentiment cards: border-left colored by community (keep Helix colors)
 - "Complete" banner: var(--green-bg) / var(--green)

 ReportView.vue:
 - Body background: var(--bg)
 - Report text area: var(--surface) card
 - Streaming cursor: var(--accent)
 - Download button: var(--accent) style

 Helix Community Colors — keep unchanged (they are semantic segment identifiers):
 - Leading Lifestyles: #4a90d9
 - Metrotechs: #7b5ea7
 - Aspirationals: #e67e22
 - Hearth and Home: #27ae60
 - Doing Fine: #c0392b
 - Fair Go: #16a085

 ---
 Part 1 — Route Architecture

 ┌─────────────────────────────────────────────────────┬──────────────────────────────────┬───────────────────────────────────────────────────────────────────────────┐
 │                        Route                        │            View File             │                                Description                                │
 ├─────────────────────────────────────────────────────┼──────────────────────────────────┼───────────────────────────────────────────────────────────────────────────┤
 │ /                                                   │ HomeView.vue (redesigned)        │ Product hub — two feature tiles + compare                                 │
 ├─────────────────────────────────────────────────────┼──────────────────────────────────┼───────────────────────────────────────────────────────────────────────────┤
 │ /social                                             │ SocialView.vue (new)             │ Social simulation project creation form (extracted from current HomeView) │
 ├─────────────────────────────────────────────────────┼──────────────────────────────────┼───────────────────────────────────────────────────────────────────────────┤
 │ /project/:id                                        │ ProjectView.vue (unchanged)      │ Project detail + simulation launcher                                      │
 ├─────────────────────────────────────────────────────┼──────────────────────────────────┼───────────────────────────────────────────────────────────────────────────┤
 │ /project/:projectId/simulation/:simulationId        │ SimulationView.vue (unchanged)   │ Live OASIS simulation                                                     │
 ├─────────────────────────────────────────────────────┼──────────────────────────────────┼───────────────────────────────────────────────────────────────────────────┤
 │ /project/:projectId/simulation/:simulationId/report │ ReportView.vue (unchanged)       │ Streamed markdown report                                                  │
 ├─────────────────────────────────────────────────────┼──────────────────────────────────┼───────────────────────────────────────────────────────────────────────────┤
 │ /wizard                                             │ WizardView.vue (full UI refresh) │ Agent Survey — 4-screen fortaris-style wizard                             │
 ├─────────────────────────────────────────────────────┼──────────────────────────────────┼───────────────────────────────────────────────────────────────────────────┤
 │ /compare                                            │ CompareView.vue (new)            │ A/B comparison — 3-step: setup → running → results                        │
 └─────────────────────────────────────────────────────┴──────────────────────────────────┴───────────────────────────────────────────────────────────────────────────┘

 ---
 Part 2 — HomeView.vue Redesign

 Visual Design

 Full-width hero landing. Two large product tiles side by side, smaller A/B tile below.

 ┌─────────────────────────────────────────────────────────┐
 │  FORTARIS   ·  Synthetic Consumer Intelligence           │
 │─────────────────────────────────────────────────────────│
 │                                                         │
 │  Choose your research method                            │
 │                                                         │
 │  ┌───────────────────────┐  ┌───────────────────────┐   │
 │  │  ◈ Social Simulation  │  │  ◉ Agent Survey       │   │
 │  │  ─────────────────── │  │  ─────────────────── │   │
 │  │  Multi-round pop-     │  │  Structured insights  │   │
 │  │  ulation dynamics.    │  │  in minutes.          │   │
 │  │  Watch opinions form  │  │  Select segments, ask │   │
 │  │  and spread across    │  │  your questions, get  │   │
 │  │  6 communities.       │  │  SSR-calibrated score │   │
 │  │                       │  │                       │   │
 │  │  500 agents           │  │  27 segments          │   │
 │  │  Multi-round          │  │  AI-recommended       │   │
 │  │  Knowledge graph      │  │  Live response feed   │   │
 │  │                       │  │                       │   │
 │  │  [Create Project →]   │  │  [Start Survey →]     │   │
 │  └───────────────────────┘  └───────────────────────┘   │
 │                                                         │
 │  ┌─────────────────────────────────────────────────┐    │
 │  │  ↔  A/B Compare — test two framings side by side│    │
 │  │                    [Open →]                     │    │
 │  └─────────────────────────────────────────────────┘    │
 └─────────────────────────────────────────────────────────┘

 Color Coding

 - Social Simulation tile: Blue accent (#4a90d9) — existing brand color
 - Agent Survey tile: Orange accent (#e85d26) — fortaris brand color
 - A/B Compare strip: Neutral dark bar, smaller, full-width

 Implementation

 - HomeView.vue: Rewrite entirely as product hub — no form logic, just three navigation tiles
 - SocialView.vue: New file containing the exact current HomeView.vue content (project creation form with name, seed text, population size, rounds). Route: /social
 - Update router to add /social and redirect the old / form links
 - Nav: Remove "New Project" and "Quick Simulate" from App.vue — replace with just "Compare" link (the hub handles the rest)

 ---
 Part 3 — Agent Survey Wizard (WizardView.vue Full Refresh)

 Current WizardView.vue is functional but uses the fortarisville blue scheme. The user requires the exact fortaris design ported to Vue 3.

 Design System (copy from fortaris globals.css)

 /* Add to WizardView.vue scoped style or new wizard.css */
 --bg: #fafaf7;
 --bg2: #f5f3ee;
 --bg3: #eeeae3;
 --surface: #ffffff;
 --border: #e2ddd6;
 --text: #1a1916;
 --text2: #6b6860;
 --accent: #e85d26;      /* orange — primary CTA */
 --accent2: #c44d1e;
 --green: #2d7a4a;
 --amber: #9a6800;
 --red: #b83030;
 font-family: 'DM Sans', system-ui;
 /* Display numbers: 'Instrument Serif' italic */

 Step Structure (matches fortaris exactly)

 Step 0 — Define Stimulus (≡ Screen1Stimulus.jsx)
 - Concept textarea (auto-grow, min 80px)
 - Category dropdown (8 options incl. Workplace policy, FMCG, Financial services)
 - Geography dropdown (6 options: Australia-wide, Sydney metro, etc.)
 - Research questions list — inline editable, type-tagged (Purchase intent, Open response, etc.)
   - Click text → edit in place; Enter/Escape to confirm/cancel
   - Delete button + undo toast (3-second dismissal)
   - "+ Add question" at bottom
 - Respondents per segment selector (chips: 3 / 5 / 10 / 20 / custom)
   - Each chip shows estimated compute time
   - Summary: "X questions × Y respondents = Z responses per segment"
 - Disabled CTA until concept filled: "Choose segments →"

 Step 1 — Select Segments (≡ Screen2Segments.jsx)
 - AI Recommendation banner (orange bg): "Help me choose" button
   - If backend asks clarifying question → show question inline → user answers → re-submit
   - On recommendation: green banner with rationale + auto-selected segments + role badges
 - Filter pills: All · $100k+ · $70–100k · Under $70k · Young & urban · Family
 - Segment cards grid (minmax 190px auto-fill):
   - Name, income, 3 tags
   - Role badge (Champion=green / Swing=amber / Stress test=red)
   - Auto-role by income if no AI recommendation; AI-assigned roles override
 - Counter: "X selected | YM population covered"
 - Sticky bottom bar: "Run simulation (X)" — disabled until ≥1 segment selected

 Step 2 — Running (≡ Screen3Simulation.jsx)
 - Header progress bar (orange fill)
 - Status: "Simulating: [segment name]" + respondents counter
 - Live aggregate intent (large centered %, shown once ≥1 segment complete)
 - Segment rows (grid: name | status dot | role-colored progress bar | % or "Y/Z"):
   - Dot: gray=pending, orange+pulse=running, green=done
   - Bar color: green=champion, amber=swing, red=stress_test
 - Live responses panel (max 8 shown, dark bg #1a1916):
   - Quotes streaming in with segment name and score label
   - Typing cursor animation while waiting
 - Done banner: "Simulation complete · X segments processed" + "View results →"
 - Stop button during simulation

 Step 3 — Results (≡ Screen4Results.jsx)
 - Export CSV / Export JSON buttons (top right)
 - Executive Summary card (left orange accent border, italic text)
   - Auto-generated from aggregate_score and champion/stress segments
 - Stat grid (4 cols): Aggregate intent (orange) · Champions · Population covered · Key risk (red)
 - Segment Breakdown — horizontal bar rows:
   - 220px name | role badge | 1fr bar | 60px % | 80px population
   - Bars sorted by score descending
   - Bar colors by role
 - Segment Insights — expandable cards:
   - Avatar (2-letter initials, rotating color per segment)
   - Large italic score
   - Expand → representative quote (italic, left-bordered) + key insight + implications
   - "Expand All / Collapse All" toggle
 - Key Tensions — risk (red bg) and opportunity (green bg) cards
 - Recommendations — numbered, title + description
 - Methodology — collapsible <details> explaining synthetic simulation
 - Follow-up action buttons (4):
   - "Test a different framing" → step 0 (keep concept)
   - "Add more segments" → step 1 (keep selections)
   - "Deepen one segment" → step 0 with respondentsPerSegment=20
   - "New simulation" → full reset

 Component Organisation

 Split into sub-components under src/components/wizard/ for maintainability:
 src/components/wizard/
 ├── WizardNav.vue          # Step pill indicator (4 steps, checkmarks, current active)
 ├── StepStimulus.vue       # Step 0 content
 ├── StepSegments.vue       # Step 1 content
 ├── StepRunning.vue        # Step 2 content
 ├── StepResults.vue        # Step 3 content
 └── SegmentCard.vue        # Reusable segment tile

 WizardView.vue becomes a thin shell: imports sub-components, owns state (step, stimulusData, selectedSegments, segmentRoles, report), passes props/emits down.

 Google Fonts

 Add to index.html:
 <link href="https://fonts.googleapis.com/css2?family=DM+Sans:ital,wght@0,400;0,500;0,600;0,700;1,400&family=Instrument+Serif:ital@1&display=swap" rel="stylesheet">

 ---
 Part 4 — A/B Compare (CompareView.vue — New)

 Route: /compare

 Step 1: Setup

 A/B Comparison

 ┌─ Scenario A ──────────────────┐  ┌─ Scenario B ──────────────────┐
 │ Label: [Your framing name]    │  │ Label: [Your framing name]    │
 │                               │  │                               │
 │ [Stimulus textarea]           │  │ [Stimulus textarea]           │
 │                               │  │                               │
 └───────────────────────────────┘  └───────────────────────────────┘

 ──── Shared settings ────────────────────────────────────────────────
 Category: [dropdown]
 Segments: [same segment picker as wizard step 1, mini version]
 Respondents per segment: [slider 3–20]

 [Run Comparison →]   (disabled until both stmuli entered + ≥1 segment)

 - Two side-by-side text areas (equal width columns)
 - Each has a "Scenario A / B" label + editable "framing name" input (for display in results)
 - Shared bottom section: category, segments, respondents
 - Segment picker uses same SegmentCard.vue sub-component as wizard

 Step 2: Running

 Running A/B Comparison...

 Scenario A  [██████░░░░░░] 50%        Scenario B  [████░░░░░░░░] 33%
 "Fair Go"                             "Fair Go"

 [Two-column grid of segment cards, each showing dual A/B progress]

 - Run both simultaneously: two calls to streamDirectSimulate() with separate abort controllers
 - State: segmentStatesA, segmentStatesB (maps of segment_id → {score, status})
 - Show per-segment dual bars — Scenario A bar on left (blue), Scenario B bar on right (orange)
 - Overall counters: "A: X/Y done | B: X/Y done"
 - Wait for BOTH streams to emit simulation_complete before advancing

 Step 3: Results

 A/B Comparison Results

 ┌─ Overall Winner: SCENARIO A ──────────────────────────────────┐
 │  3.4 / 5.0  vs  2.9 / 5.0   (Δ +0.5 in favour of A)         │
 └───────────────────────────────────────────────────────────────┘

 SEGMENT BREAKDOWN  ← sorted by |Δ| descending

 Segment Name      [A: ████████ 68%]  ▼ −26%  [B: █████ 42%]
 Segment Name      [A: █████ 42%]     ▲ +29%  [B: ████████ 71%]
 ...

 Δ colour: red if A loses that segment, green if A wins

 KEY DIVERGENCES  (|Δ| ≥ 15%)
 • Fair Go strongly prefers Scenario B (+31%) — cost framing resonates
 • Leading Lifestyles leans Scenario A (+12%) — premium angle lands

 CONVERGING SEGMENTS  (|Δ| < 5%)
 • Dual-income family · Home-proud DIY (both scenarios perform similarly)

 [Export Comparison JSON]  [Test Another Pair]  [Back to Home]

 Divergence table columns: Segment name | Scenario A bar + % | Δ badge | Scenario B bar + %
 - Δ badge: green + "▲ +X%" if A wins, red + "▼ −X%" if B wins
 - Sorted by absolute Δ descending
 - Segment name shows role badge if assigned

 API Call

 Use existing streamDirectSimulate() (api.js) — called twice concurrently with separate payloads (same segment_ids/respondents but different stimulus). Results from both simulation_complete events are diffed in the component.

 No new backend endpoint needed — the existing POST /api/direct-simulate handles each scenario independently.

 ---
 Part 5 — Navigation Update (App.vue)

 Remove: "New Project", "Quick Simulate" (they're on the home page now)
 Add: "Compare" link → /compare

 FORTARIS  ·  Population Simulation       [Compare]

 ---
 Critical Files Summary

 ┌──────────────┬─────────────────────────────────────────────────┬───────────────────────────────────────────────────────────────────┐
 │    Action    │                      File                       │                              Change                               │
 ├──────────────┼─────────────────────────────────────────────────┼───────────────────────────────────────────────────────────────────┤
 │ NEW          │ frontend/src/assets/chalk-signal.css            │ Global CSS custom properties (Chalk & Signal tokens)              │
 ├──────────────┼─────────────────────────────────────────────────┼───────────────────────────────────────────────────────────────────┤
 │ EDIT         │ frontend/index.html                             │ Add Google Fonts: DM Sans, DM Mono, Instrument Serif              │
 ├──────────────┼─────────────────────────────────────────────────┼───────────────────────────────────────────────────────────────────┤
 │ EDIT         │ frontend/src/main.js                            │ Import chalk-signal.css                                           │
 ├──────────────┼─────────────────────────────────────────────────┼───────────────────────────────────────────────────────────────────┤
 │ EDIT         │ frontend/src/App.vue                            │ Apply Chalk & Signal to nav; add "Compare" link; remove old links │
 ├──────────────┼─────────────────────────────────────────────────┼───────────────────────────────────────────────────────────────────┤
 │ REWRITE      │ frontend/src/views/HomeView.vue                 │ Product hub with 3 tiles (Chalk & Signal styled)                  │
 ├──────────────┼─────────────────────────────────────────────────┼───────────────────────────────────────────────────────────────────┤
 │ NEW          │ frontend/src/views/SocialView.vue               │ Current HomeView content → Chalk & Signal styled                  │
 ├──────────────┼─────────────────────────────────────────────────┼───────────────────────────────────────────────────────────────────┤
 │ EDIT         │ frontend/src/views/ProjectView.vue              │ Migrate all colors/fonts to CSS tokens                            │
 ├──────────────┼─────────────────────────────────────────────────┼───────────────────────────────────────────────────────────────────┤
 │ EDIT         │ frontend/src/views/SimulationView.vue           │ Migrate all colors/fonts to CSS tokens                            │
 ├──────────────┼─────────────────────────────────────────────────┼───────────────────────────────────────────────────────────────────┤
 │ EDIT         │ frontend/src/views/ReportView.vue               │ Migrate all colors/fonts to CSS tokens                            │
 ├──────────────┼─────────────────────────────────────────────────┼───────────────────────────────────────────────────────────────────┤
 │ FULL REFRESH │ frontend/src/views/WizardView.vue               │ Thin shell, delegates to sub-components                           │
 ├──────────────┼─────────────────────────────────────────────────┼───────────────────────────────────────────────────────────────────┤
 │ NEW          │ frontend/src/components/wizard/WizardNav.vue    │ Step pill indicator (fortaris style)                              │
 ├──────────────┼─────────────────────────────────────────────────┼───────────────────────────────────────────────────────────────────┤
 │ NEW          │ frontend/src/components/wizard/StepStimulus.vue │ Step 0 — fortaris Screen1 ported to Vue                           │
 ├──────────────┼─────────────────────────────────────────────────┼───────────────────────────────────────────────────────────────────┤
 │ NEW          │ frontend/src/components/wizard/StepSegments.vue │ Step 1 — fortaris Screen2 ported to Vue                           │
 ├──────────────┼─────────────────────────────────────────────────┼───────────────────────────────────────────────────────────────────┤
 │ NEW          │ frontend/src/components/wizard/StepRunning.vue  │ Step 2 — fortaris Screen3 ported to Vue                           │
 ├──────────────┼─────────────────────────────────────────────────┼───────────────────────────────────────────────────────────────────┤
 │ NEW          │ frontend/src/components/wizard/StepResults.vue  │ Step 3 — fortaris Screen4 ported to Vue                           │
 ├──────────────┼─────────────────────────────────────────────────┼───────────────────────────────────────────────────────────────────┤
 │ NEW          │ frontend/src/components/wizard/SegmentCard.vue  │ Reusable segment tile                                             │
 ├──────────────┼─────────────────────────────────────────────────┼───────────────────────────────────────────────────────────────────┤
 │ NEW          │ frontend/src/views/CompareView.vue              │ A/B compare — 3 steps, Chalk & Signal styled                      │
 ├──────────────┼─────────────────────────────────────────────────┼───────────────────────────────────────────────────────────────────┤
 │ EDIT         │ frontend/src/router/index.js                    │ Add /social, /compare routes                                      │
 └──────────────┴─────────────────────────────────────────────────┴───────────────────────────────────────────────────────────────────┘

 Reuse from existing codebase:
 - src/services/api.js — suggestSegments(), streamDirectSimulate() already exist
 - src/data/segmentDisplayNames.js — DISPLAY_NAMES, SEGMENT_GROUPS already exist

 Reference source (port to Vue, do NOT import):
 - fortaris/frontend/components/Screen1Stimulus.jsx → StepStimulus.vue
 - fortaris/frontend/components/Screen2Segments.jsx → StepSegments.vue
 - fortaris/frontend/components/Screen3Simulation.jsx → StepRunning.vue
 - fortaris/frontend/components/Screen4Results.jsx → StepResults.vue
 - fortaris/frontend/app/globals.css → source of all Chalk & Signal tokens

 ---
 Verification

 1. Theme: All views use warm chalk background (#fafaf7), orange CTA buttons, DM Sans font — no navy/blue anywhere except Helix community colors
 2. Home: / shows two product tiles + A/B compare strip; all Chalk & Signal styled
 3. Social flow: Tile → /social (project form) → /project/:id → simulation → report — all in Chalk & Signal
 4. Agent Survey: Tile → /wizard shows 4-step flow matching fortaris Screen1–4 with orange accent
   - AI segment suggestion works (green banner when recommended)
   - Inline question editing works (click to edit, Enter to save)
   - Live responses stream in dark terminal panel during simulation
   - Results show score bars, expandable insight cards, tensions, recommendations
 5. A/B Compare: Nav "Compare" → /compare → two stimulus inputs → shared segments → dual streaming → divergence table sorted by |Δ|
 6. No blue: grep -r "#4a90d9\|#1a1a2e" frontend/src returns zero results (except Helix community colors which are intentional)