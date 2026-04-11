<template>
  <div class="compare-view">

    <!-- ══ STEP 0 — Setup ══ -->
    <div v-if="step === 0" class="screen">
      <div class="screen-header">
        <h1 class="page-title">A/B Compare</h1>
        <p class="page-sub">Test two framings of the same stimulus side by side and see where they diverge.</p>
      </div>

      <!-- Two stimulus columns -->
      <div class="ab-cols">
        <div class="ab-col">
          <div class="ab-col-header">
            <span class="ab-label ab-label-a">Scenario A</span>
            <input v-model="labelA" class="ab-name-input" placeholder="Framing name…" />
          </div>
          <textarea
            v-model="stimulusA"
            class="ab-textarea"
            rows="8"
            placeholder="Describe Scenario A…"
          ></textarea>
        </div>
        <div class="ab-col">
          <div class="ab-col-header">
            <span class="ab-label ab-label-b">Scenario B</span>
            <input v-model="labelB" class="ab-name-input" placeholder="Framing name…" />
          </div>
          <textarea
            v-model="stimulusB"
            class="ab-textarea"
            rows="8"
            placeholder="Describe Scenario B…"
          ></textarea>
        </div>
      </div>

      <!-- Shared settings -->
      <div class="shared-section">
        <div class="section-title">Shared settings</div>

        <div class="two-col">
          <div>
            <label class="label">Category</label>
            <select v-model="category" class="field-select">
              <option value="">Select a category…</option>
              <option>Work Arrangements</option>
              <option>Compensation &amp; Benefits</option>
              <option>Team Structure</option>
              <option>HR Policy</option>
              <option>Technology &amp; Tools</option>
              <option>Strategy &amp; Direction</option>
              <option>Communications / Messaging</option>
              <option>Other</option>
            </select>
          </div>
          <div>
            <label class="label">Respondents per segment</label>
            <div class="resp-row">
              <button
                v-for="n in [3, 5, 10]"
                :key="n"
                class="resp-chip"
                :class="{ sel: respondentsPerSegment === n }"
                @click="respondentsPerSegment = n"
              >{{ n }}</button>
              <input
                v-model.number="respondentsPerSegment"
                type="number"
                min="1"
                max="20"
                class="resp-custom"
                placeholder="Custom"
              />
            </div>
          </div>
        </div>

        <!-- Segment selection -->
        <label class="label" style="margin-top:1.25rem;">Segments</label>
        <div class="filter-row">
          <button
            v-for="f in FILTERS"
            :key="f.key"
            class="filter-pill"
            :class="{ on: activeFilter === f.key }"
            @click="activeFilter = f.key"
          >{{ f.label }}</button>
        </div>
        <div v-for="group in visibleGroups" :key="group.label">
          <div class="community-head">{{ group.label }}</div>
          <div class="seg-grid">
            <div
              v-for="id in group.ids"
              :key="id"
              class="seg-card-mini"
              :class="{ sel: selectedIds.has(id) }"
              @click="toggleSeg(id)"
            >
              <div class="scm-check">{{ selectedIds.has(id) ? '✓' : '' }}</div>
              <div class="scm-name">{{ segName(id) }}</div>
              <div class="scm-inc">{{ segInc(id) }}</div>
            </div>
          </div>
        </div>

        <div style="font-size:0.8125rem; color:var(--text3); margin-top:0.75rem;">
          {{ selectedIds.size }} segment{{ selectedIds.size !== 1 ? 's' : '' }} selected
        </div>
      </div>

      <div class="btn-row">
        <router-link to="/" class="btn btn-secondary">← Home</router-link>
        <button
          class="btn btn-accent"
          :disabled="!stimulusA.trim() || !stimulusB.trim() || selectedIds.size < 1"
          @click="startComparison"
        >
          Run Comparison →
        </button>
      </div>
    </div>

    <!-- ══ STEP 1 — Running ══ -->
    <div v-else-if="step === 1" class="screen">
      <div class="screen-header">
        <h1 class="page-title">Running A/B Comparison…</h1>
      </div>

      <!-- Dual progress bars -->
      <div class="dual-prog">
        <div class="prog-col">
          <div class="prog-col-label ab-label-a">{{ labelA || 'Scenario A' }}</div>
          <div class="prog-wrap">
            <div class="prog-fill prog-fill-a" :style="{ width: progressA + '%' }" />
          </div>
          <div class="prog-pct">{{ Math.round(progressA) }}%</div>
        </div>
        <div class="prog-col">
          <div class="prog-col-label ab-label-b">{{ labelB || 'Scenario B' }}</div>
          <div class="prog-wrap">
            <div class="prog-fill prog-fill-b" :style="{ width: progressB + '%' }" />
          </div>
          <div class="prog-pct">{{ Math.round(progressB) }}%</div>
        </div>
      </div>

      <!-- Segment dual rows -->
      <div class="dual-rows-card">
        <div v-for="id in runningIds" :key="id" class="dual-row">
          <div class="dr-name">{{ segName(id) }}</div>
          <div class="dr-bars">
            <div class="dr-bar-wrap">
              <div class="dr-bar-label dr-label-a">A</div>
              <div class="dr-bar-bg">
                <div class="dr-bar dr-bar-a"
                  :style="{ width: segProgressA(id) + '%' }"
                />
              </div>
              <div class="dr-pct">{{ segScoreA(id) !== null ? Math.round(segScoreA(id)) + '%' : '…' }}</div>
            </div>
            <div class="dr-bar-wrap">
              <div class="dr-bar-label dr-label-b">B</div>
              <div class="dr-bar-bg">
                <div class="dr-bar dr-bar-b"
                  :style="{ width: segProgressB(id) + '%' }"
                />
              </div>
              <div class="dr-pct">{{ segScoreB(id) !== null ? Math.round(segScoreB(id)) + '%' : '…' }}</div>
            </div>
          </div>
        </div>
      </div>

      <!-- Counters -->
      <div class="running-counter">
        A: {{ doneCountA }}/{{ runningIds.length }} done &nbsp;|&nbsp; B: {{ doneCountB }}/{{ runningIds.length }} done
      </div>

      <!-- Stop -->
      <div style="display:flex; justify-content:flex-end; margin-top:0.5rem;">
        <button class="btn btn-secondary" @click="stopComparison">Stop</button>
      </div>
    </div>

    <!-- ══ STEP 2 — Results ══ -->
    <div v-else-if="step === 2" class="screen">
      <div class="screen-header">
        <h1 class="page-title">A/B Comparison Results</h1>
      </div>

      <!-- Winner banner -->
      <div class="winner-banner" :class="winnerClass">
        <div class="winner-left">
          <div class="winner-label">Overall Winner: {{ winnerLabel }}</div>
          <div class="winner-scores">
            {{ labelA || 'Scenario A' }}: <strong>{{ scoreAgg(statesA) }}%</strong>
            &nbsp;vs&nbsp;
            {{ labelB || 'Scenario B' }}: <strong>{{ scoreAgg(statesB) }}%</strong>
            &nbsp;—&nbsp;
            <span>Δ {{ Math.abs(aggDelta).toFixed(1) }} in favour of {{ aggDelta >= 0 ? (labelA || 'A') : (labelB || 'B') }}</span>
          </div>
        </div>
      </div>

      <!-- Divergence table -->
      <div class="section-title">Segment Breakdown</div>
      <div class="diverg-card">
        <div v-for="row in divergenceRows" :key="row.id" class="diverg-row">
          <div class="diverg-name">{{ row.name }}</div>
          <div class="diverg-bars">
            <div class="diverg-bar-wrap">
              <div class="diverg-bar-bg">
                <div class="diverg-bar diverg-bar-a" :style="{ width: row.scoreA + '%' }" />
              </div>
              <span class="diverg-pct">{{ row.scoreA }}%</span>
            </div>
            <div class="diverg-delta" :class="row.delta >= 0 ? 'delta-pos' : 'delta-neg'">
              {{ row.delta >= 0 ? '▲' : '▼' }} {{ Math.abs(row.delta).toFixed(0) }}%
            </div>
            <div class="diverg-bar-wrap">
              <div class="diverg-bar-bg">
                <div class="diverg-bar diverg-bar-b" :style="{ width: row.scoreB + '%' }" />
              </div>
              <span class="diverg-pct">{{ row.scoreB }}%</span>
            </div>
          </div>
        </div>
      </div>

      <!-- Key divergences -->
      <div v-if="keyDivergences.length">
        <div class="section-title">Key Divergences (|Δ| ≥ 15%)</div>
        <div class="diverg-insights">
          <div v-for="d in keyDivergences" :key="d.id" class="diverg-insight" :class="d.favours === 'A' ? 'di-a' : 'di-b'">
            <span class="di-name">{{ d.name }}</span>
            strongly prefers
            <strong>{{ d.favours === 'A' ? (labelA || 'Scenario A') : (labelB || 'Scenario B') }}</strong>
            (+{{ Math.abs(d.delta).toFixed(0) }}%)
          </div>
        </div>
      </div>

      <!-- Converging segments -->
      <div v-if="convergingSegments.length">
        <div class="section-title">Converging Segments (|Δ| &lt; 5%)</div>
        <div class="converging-list">
          <span v-for="c in convergingSegments" :key="c.id" class="converging-tag">{{ c.name }}</span>
        </div>
      </div>

      <!-- Actions -->
      <div class="action-row">
        <button class="btn btn-secondary" @click="exportComparison">Export JSON</button>
        <button class="btn btn-secondary" @click="resetComparison">Test Another Pair</button>
        <router-link to="/" class="btn btn-secondary">← Back to Home</router-link>
      </div>
    </div>

  </div>
</template>

<script setup>
import { ref, reactive, computed } from 'vue'
import { DISPLAY_NAMES, SEGMENT_GROUPS } from '../data/segmentDisplayNames.js'
import { streamDirectSimulate } from '../services/api.js'

// ── Setup state ──────────────────────────────────────────────────────────────
const step = ref(0)
const stimulusA = ref('')
const stimulusB = ref('')
const labelA = ref('')
const labelB = ref('')
const category = ref('')
const respondentsPerSegment = ref(5)
const selectedIds = reactive(new Set())
const activeFilter = ref('all')

const FILTERS = [
  { key: 'all',  label: 'All' },
  { key: 'high', label: '$100k+' },
  { key: 'mid',  label: '$70–100k' },
  { key: 'low',  label: 'Under $70k' },
]

const visibleGroups = computed(() =>
  SEGMENT_GROUPS.map(g => {
    let ids = g.ids
    if (activeFilter.value === 'high') ids = ids.filter(id => DISPLAY_NAMES[id]?.group === 'high')
    if (activeFilter.value === 'mid')  ids = ids.filter(id => DISPLAY_NAMES[id]?.group === 'mid')
    if (activeFilter.value === 'low')  ids = ids.filter(id => DISPLAY_NAMES[id]?.group === 'low')
    return { ...g, ids }
  }).filter(g => g.ids.length > 0)
)

function segName(id) { return DISPLAY_NAMES[id]?.name || id }
function segInc(id)  { return DISPLAY_NAMES[id]?.income || '' }

function toggleSeg(id) {
  if (selectedIds.has(id)) selectedIds.delete(id)
  else selectedIds.add(id)
}

// ── Running state ────────────────────────────────────────────────────────────
const runningIds = ref([])
const statesA = reactive({}) // id → { score, received, status }
const statesB = reactive({})
let controllerA = null
let controllerB = null
let doneA = false
let doneB = false

const totalRespondents = computed(() => runningIds.value.length * respondentsPerSegment.value)

const progressA = computed(() => {
  const done = Object.values(statesA).reduce((s, st) => s + st.received, 0)
  return totalRespondents.value ? Math.round((done / totalRespondents.value) * 100) : 0
})

const progressB = computed(() => {
  const done = Object.values(statesB).reduce((s, st) => s + st.received, 0)
  return totalRespondents.value ? Math.round((done / totalRespondents.value) * 100) : 0
})

const doneCountA = computed(() => Object.values(statesA).filter(s => s.status === 'done').length)
const doneCountB = computed(() => Object.values(statesB).filter(s => s.status === 'done').length)

function segProgressA(id) {
  const s = statesA[id]
  if (!s) return 0
  if (s.status === 'done') return 100
  return Math.round((s.received / respondentsPerSegment.value) * 100)
}

function segProgressB(id) {
  const s = statesB[id]
  if (!s) return 0
  if (s.status === 'done') return 100
  return Math.round((s.received / respondentsPerSegment.value) * 100)
}

function segScoreA(id) { return statesA[id]?.score ?? null }
function segScoreB(id) { return statesB[id]?.score ?? null }

function makeHandler(states, label) {
  return function (data) {
    if (data.event === 'segment_start') {
      if (states[data.segment_id]) states[data.segment_id].status = 'running'
    }
    if (data.event === 'response') {
      const s = states[data.segment_id]
      if (s) {
        s.received = data.respondent_index
        s.score = data.score
      }
    }
    if (data.event === 'segment_complete') {
      const s = states[data.segment_id]
      if (s) {
        s.status = 'done'
        s.score = data.final_score
        s.received = respondentsPerSegment.value
      }
    }
    if (data.event === 'simulation_complete') {
      if (label === 'A') {
        doneA = true
        if (doneB) step.value = 2
      } else {
        doneB = true
        if (doneA) step.value = 2
      }
    }
  }
}

function startComparison() {
  const ids = [...selectedIds]
  runningIds.value = ids
  doneA = false
  doneB = false

  // Init states
  for (const id of ids) {
    statesA[id] = { score: null, received: 0, status: 'pending' }
    statesB[id] = { score: null, received: 0, status: 'pending' }
  }

  step.value = 1

  const basePayload = {
    category: category.value,
    questions: [],
    segment_ids: ids,
    respondents_per_segment: respondentsPerSegment.value,
    segment_roles: Object.fromEntries(ids.map(id => [id, 'swing'])),
  }

  controllerA = streamDirectSimulate(
    { ...basePayload, stimulus: stimulusA.value },
    makeHandler(statesA, 'A'),
    (err) => { if (!err) { doneA = true; if (doneB) step.value = 2 } },
  )

  controllerB = streamDirectSimulate(
    { ...basePayload, stimulus: stimulusB.value },
    makeHandler(statesB, 'B'),
    (err) => { if (!err) { doneB = true; if (doneA) step.value = 2 } },
  )
}

function stopComparison() {
  if (controllerA) controllerA.abort()
  if (controllerB) controllerB.abort()
  step.value = 0
}

// ── Results state ────────────────────────────────────────────────────────────
function scoreAgg(states) {
  const done = Object.values(states).filter(s => s.score !== null)
  if (!done.length) return 0
  return Math.round(done.reduce((s, st) => s + st.score, 0) / done.length)
}

const aggDelta = computed(() => scoreAgg(statesA) - scoreAgg(statesB))

const winnerClass = computed(() => aggDelta.value >= 0 ? 'winner-a' : 'winner-b')

const winnerLabel = computed(() => {
  if (Math.abs(aggDelta.value) < 2) return 'TIE'
  return aggDelta.value >= 0 ? (labelA.value || 'SCENARIO A') : (labelB.value || 'SCENARIO B')
})

const divergenceRows = computed(() =>
  runningIds.value.map(id => ({
    id,
    name: segName(id),
    scoreA: Math.round(statesA[id]?.score ?? 0),
    scoreB: Math.round(statesB[id]?.score ?? 0),
    delta: Math.round((statesA[id]?.score ?? 0) - (statesB[id]?.score ?? 0)),
  })).sort((a, b) => Math.abs(b.delta) - Math.abs(a.delta))
)

const keyDivergences = computed(() =>
  divergenceRows.value
    .filter(r => Math.abs(r.delta) >= 15)
    .map(r => ({ ...r, favours: r.delta >= 0 ? 'A' : 'B' }))
)

const convergingSegments = computed(() =>
  divergenceRows.value.filter(r => Math.abs(r.delta) < 5)
)

function exportComparison() {
  const data = {
    scenarioA: { label: labelA.value || 'Scenario A', stimulus: stimulusA.value, scores: { ...statesA } },
    scenarioB: { label: labelB.value || 'Scenario B', stimulus: stimulusB.value, scores: { ...statesB } },
    divergence: divergenceRows.value,
  }
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `kaya-compare-${Date.now()}.json`
  a.click()
  URL.revokeObjectURL(url)
}

function resetComparison() {
  stimulusA.value = ''
  stimulusB.value = ''
  labelA.value = ''
  labelB.value = ''
  Object.keys(statesA).forEach(k => delete statesA[k])
  Object.keys(statesB).forEach(k => delete statesB[k])
  runningIds.value = []
  doneA = false
  doneB = false
  step.value = 0
}
</script>

<style scoped>
.compare-view {
  max-width: 1000px;
  margin: 0 auto;
}

.screen {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
  animation: fadeUp 0.2s ease;
  padding-bottom: 3rem;
}

@keyframes fadeUp {
  from { opacity: 0; transform: translateY(5px); }
  to   { opacity: 1; transform: none; }
}

.screen-header {
  margin-bottom: 0.25rem;
}

.page-title {
  font-family: 'Instrument Serif', serif;
  font-style: italic;
  font-size: 2rem;
  color: var(--text);
  margin-bottom: 6px;
  letter-spacing: -0.02em;
}

.page-sub {
  font-size: 0.9375rem;
  color: var(--text3);
}

/* A/B columns */
.ab-cols {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 1.25rem;
}

.ab-col {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.ab-col-header {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.ab-label {
  font-size: 0.75rem;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  padding: 3px 10px;
  border-radius: 6px;
  white-space: nowrap;
  flex-shrink: 0;
}

.ab-label-a { background: #e8f0ff; color: #4a6fa5; }
.ab-label-b { background: var(--accent-bg); color: var(--accent2); }

.ab-name-input {
  flex: 1;
  padding: 6px 10px;
  font-size: 0.875rem;
  border: 0.5px solid var(--border2);
  border-radius: 8px;
  background: var(--surface);
  color: var(--text);
  font-family: inherit;
}

.ab-name-input:focus {
  outline: none;
  border-color: var(--accent);
}

.ab-textarea {
  width: 100%;
  padding: 12px 14px;
  font-size: 0.9375rem;
  font-family: inherit;
  border: 0.5px solid var(--border2);
  border-radius: var(--radius);
  background: var(--surface);
  color: var(--text);
  resize: vertical;
  min-height: 160px;
  line-height: 1.6;
  transition: border-color 0.15s;
}

.ab-textarea:focus {
  outline: none;
  border-color: var(--accent);
}

/* Shared section */
.shared-section {
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 1.5rem;
}

.section-title {
  font-size: 0.75rem;
  font-weight: 500;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: var(--text3);
  margin: 2rem 0 1rem;
  display: flex;
  align-items: center;
  gap: 10px;
}

.section-title::after {
  content: '';
  flex: 1;
  height: 0.5px;
  background: var(--border);
}

.section-title:first-child { margin-top: 0; }

.label {
  font-size: 0.75rem;
  font-weight: 500;
  color: var(--text2);
  letter-spacing: 0.04em;
  text-transform: uppercase;
  display: block;
  margin-bottom: 8px;
}

.two-col {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

.field-select {
  width: 100%;
  padding: 11px 14px;
  font-size: 0.9375rem;
  font-family: inherit;
  border: 0.5px solid var(--border2);
  border-radius: var(--radius);
  background: var(--surface);
  color: var(--text);
  cursor: pointer;
}

.field-select:focus {
  outline: none;
  border-color: var(--accent);
}

.resp-row {
  display: flex;
  gap: 8px;
  align-items: center;
}

.resp-chip {
  padding: 8px 14px;
  border-radius: 8px;
  font-size: 0.875rem;
  cursor: pointer;
  border: 0.5px solid var(--border2);
  background: var(--surface);
  color: var(--text2);
  font-family: inherit;
  transition: all 0.12s;
}

.resp-chip.sel {
  border-color: var(--accent);
  background: var(--accent-bg);
  color: var(--accent);
}

.resp-custom {
  width: 80px;
  padding: 8px 10px;
  font-size: 0.875rem;
  border: 0.5px solid var(--border2);
  border-radius: 8px;
  background: var(--surface);
  color: var(--text);
  font-family: inherit;
}

.resp-custom:focus {
  outline: none;
  border-color: var(--accent);
}

/* Filter pills */
.filter-row {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 1rem;
}

.filter-pill {
  padding: 6px 14px;
  border-radius: 20px;
  font-size: 0.8125rem;
  cursor: pointer;
  border: 0.5px solid var(--border);
  color: var(--text3);
  background: var(--surface);
  transition: all 0.12s;
  user-select: none;
  font-family: inherit;
}

.filter-pill.on {
  background: var(--text);
  color: var(--surface);
  border-color: var(--text);
}

.community-head {
  font-size: 0.75rem;
  font-weight: 500;
  letter-spacing: 0.06em;
  color: var(--text2);
  text-transform: uppercase;
  margin: 1rem 0 0.5rem;
  padding-bottom: 0.25rem;
  border-bottom: 0.5px solid var(--border);
}

/* Mini segment cards */
.seg-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
  gap: 6px;
  margin-bottom: 0.25rem;
}

.seg-card-mini {
  padding: 8px 10px;
  border: 0.5px solid var(--border);
  border-radius: 8px;
  cursor: pointer;
  background: var(--surface);
  transition: all 0.12s;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.seg-card-mini:hover {
  border-color: var(--border2);
  background: var(--bg2);
}

.seg-card-mini.sel {
  border-color: var(--accent);
  background: var(--accent-bg);
}

.scm-check {
  font-size: 0.625rem;
  color: var(--accent);
  font-weight: 700;
  height: 12px;
}

.scm-name {
  font-size: 0.8125rem;
  font-weight: 500;
  color: var(--text);
}

.seg-card-mini.sel .scm-name { color: var(--accent2); }

.scm-inc {
  font-size: 0.6875rem;
  color: var(--text3);
}

/* Buttons */
.btn-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 0.5rem;
}

.btn {
  padding: 11px 24px;
  border-radius: var(--radius);
  font-size: 0.9375rem;
  font-family: inherit;
  cursor: pointer;
  font-weight: 500;
  transition: all 0.15s;
  border: none;
  text-decoration: none;
  display: inline-flex;
  align-items: center;
}

.btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.btn-accent {
  background: var(--accent);
  color: #fff;
}

.btn-accent:not(:disabled):hover {
  background: var(--accent2);
}

.btn-secondary {
  background: transparent;
  color: var(--text2);
  border: 0.5px solid var(--border2);
}

.btn-secondary:hover {
  border-color: var(--border);
  color: var(--text);
}

/* Running step */
.dual-prog {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 1.25rem;
  margin-bottom: 0.5rem;
}

.prog-col {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.prog-col-label {
  font-size: 0.75rem;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  padding: 2px 8px;
  border-radius: 4px;
  display: inline-block;
  width: fit-content;
}

.prog-wrap {
  height: 6px;
  background: var(--bg3);
  border-radius: 3px;
  overflow: hidden;
}

.prog-fill {
  height: 100%;
  border-radius: 3px;
  transition: width 0.4s ease;
}

.prog-fill-a { background: #4a6fa5; }
.prog-fill-b { background: var(--accent); }

.prog-pct {
  font-size: 0.8125rem;
  font-family: 'DM Mono', monospace;
  color: var(--text3);
}

.dual-rows-card {
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 0.5rem 1.5rem;
}

.dual-row {
  display: grid;
  grid-template-columns: 180px 1fr;
  align-items: center;
  gap: 14px;
  padding: 0.75rem 0;
  border-bottom: 0.5px solid var(--border);
}

.dual-row:last-child { border-bottom: none; }

.dr-name {
  font-size: 0.875rem;
  font-weight: 500;
  color: var(--text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.dr-bars {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.dr-bar-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
}

.dr-bar-label {
  font-size: 0.625rem;
  font-weight: 700;
  width: 12px;
  flex-shrink: 0;
}

.dr-label-a { color: #4a6fa5; }
.dr-label-b { color: var(--accent); }

.dr-bar-bg {
  flex: 1;
  height: 5px;
  background: var(--bg3);
  border-radius: 3px;
  overflow: hidden;
}

.dr-bar {
  height: 100%;
  border-radius: 3px;
  transition: width 0.5s ease;
}

.dr-bar-a { background: #4a6fa5; }
.dr-bar-b { background: var(--accent); }

.dr-pct {
  font-size: 0.75rem;
  font-family: 'DM Mono', monospace;
  color: var(--text3);
  min-width: 36px;
  text-align: right;
}

.running-counter {
  font-size: 0.8125rem;
  color: var(--text3);
  text-align: center;
}

/* Results step */
.winner-banner {
  border-radius: var(--radius-lg);
  padding: 1.25rem 1.75rem;
  margin-bottom: 0.5rem;
}

.winner-a { background: #e8f0ff; border: 0.5px solid #b8ccee; }
.winner-b { background: var(--accent-bg); border: 0.5px solid var(--accent-bd); }

.winner-label {
  font-size: 0.875rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--text);
  margin-bottom: 4px;
}

.winner-scores {
  font-size: 0.9375rem;
  color: var(--text2);
}

/* Divergence table */
.diverg-card {
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 0.5rem 1.5rem;
}

.diverg-row {
  display: grid;
  grid-template-columns: 180px 1fr;
  align-items: center;
  gap: 14px;
  padding: 0.75rem 0;
  border-bottom: 0.5px solid var(--border);
}

.diverg-row:last-child { border-bottom: none; }

.diverg-name {
  font-size: 0.875rem;
  font-weight: 500;
  color: var(--text);
}

.diverg-bars {
  display: flex;
  align-items: center;
  gap: 8px;
}

.diverg-bar-wrap {
  display: flex;
  align-items: center;
  gap: 6px;
  flex: 1;
}

.diverg-bar-bg {
  flex: 1;
  height: 8px;
  background: var(--bg3);
  border-radius: 4px;
  overflow: hidden;
}

.diverg-bar {
  height: 100%;
  border-radius: 4px;
}

.diverg-bar-a { background: #4a6fa5; }
.diverg-bar-b { background: var(--accent); }

.diverg-pct {
  font-family: 'DM Mono', monospace;
  font-size: 0.8125rem;
  min-width: 38px;
  text-align: right;
}

.diverg-delta {
  font-size: 0.8125rem;
  font-weight: 700;
  font-family: 'DM Mono', monospace;
  min-width: 60px;
  text-align: center;
}

.delta-pos { color: #4a6fa5; }
.delta-neg { color: var(--accent); }

/* Divergence insights */
.diverg-insights {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.diverg-insight {
  font-size: 0.875rem;
  color: var(--text2);
  padding: 8px 14px;
  border-radius: 8px;
}

.di-a { background: #e8f0ff; }
.di-b { background: var(--accent-bg); }

/* Converging */
.converging-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.converging-tag {
  font-size: 0.8125rem;
  color: var(--text2);
  background: var(--bg2);
  padding: 5px 12px;
  border-radius: 8px;
  border: 0.5px solid var(--border);
}

/* Action row */
.action-row {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 0.5rem;
}

@media (max-width: 640px) {
  .ab-cols, .two-col, .dual-prog {
    grid-template-columns: 1fr;
  }
}
</style>
