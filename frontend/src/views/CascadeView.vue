<template>
  <div class="cascade-page">
    <div class="cascade-container">

      <!-- Header -->
      <div class="cascade-header">
        <div class="cascade-badge">📈 Opinion Cascade</div>
        <h1 class="cascade-title">Model opinion shifts across time</h1>
        <p class="cascade-sub">Inject events between simulation phases to see how employee sentiment shifts. What happens after 3 months of uncertainty, or a town hall, or a manager briefing?</p>
      </div>

      <!-- Builder -->
      <div v-if="phase === 'build'" class="cascade-builder">

        <!-- Base scenario -->
        <div class="builder-section">
          <label class="builder-label">Base Scenario</label>
          <textarea
            v-model="baseScenario"
            class="builder-textarea"
            placeholder="Describe the policy, product, or proposal being tested…"
            rows="4"
          ></textarea>
        </div>

        <!-- Phases -->
        <div class="phases-section">
          <div class="phases-header">
            <span class="builder-label">Simulation Phases</span>
            <button
              v-if="phases.length < 3"
              class="add-phase-btn"
              @click="addPhase"
            >+ Add Phase</button>
          </div>

          <div class="phases-list">
            <div v-for="(p, i) in phases" :key="i" class="phase-card">
              <div class="phase-header">
                <div class="phase-number">Phase {{ i + 1 }}</div>
                <input
                  v-model="p.label"
                  class="phase-label-input"
                  :placeholder="i === 0 ? 'e.g. Baseline' : `e.g. After 3 months of media coverage`"
                />
                <button v-if="i > 0" class="remove-phase-btn" @click="removePhase(i)">×</button>
              </div>
              <div v-if="i > 0" class="phase-event">
                <label class="phase-event-label">What changes in this phase?</label>
                <textarea
                  v-model="p.event_description"
                  class="phase-event-input"
                  :placeholder="`e.g. '6 months of negative media focusing on cost impact for rural families. Opposition campaign highlights implementation risks.'`"
                  rows="2"
                ></textarea>
              </div>
              <div v-else class="phase-baseline-note">
                Baseline phase — runs the scenario with no prior context.
              </div>
            </div>
          </div>
        </div>

        <button
          class="run-cascade-btn"
          :disabled="!canRun"
          @click="startCascade"
        >
          Run {{ phases.length }}-Phase Cascade →
        </button>
      </div>

      <!-- Running phase -->
      <div v-if="phase === 'running'" class="cascade-running">
        <div class="running-header">
          <div class="running-title">Running cascade…</div>
          <div class="running-sub">{{ currentMessage }}</div>
        </div>

        <!-- Phase progress bars -->
        <div class="phase-progress-list">
          <div v-for="(p, i) in phases" :key="i" class="phase-progress-item">
            <div class="pp-header">
              <span class="pp-label">Phase {{ i + 1 }}: {{ p.label }}</span>
              <span class="pp-status" :class="phaseStatusClass(i)">{{ phaseStatusLabel(i) }}</span>
            </div>
            <div class="pp-bar">
              <div class="pp-bar-fill" :class="phaseStatusClass(i)" :style="{ width: phaseBarWidth(i) }"></div>
            </div>
            <!-- Community scores if complete -->
            <div v-if="phaseResults[i]" class="pp-scores">
              <span
                v-for="(scores, community) in phaseResults[i].community_scores"
                :key="community"
                class="pp-score-chip"
                :class="scoreChipClass(scores.mean)"
              >{{ communityShort(community) }} {{ scores.mean?.toFixed(1) }}</span>
            </div>
          </div>
        </div>

        <div class="running-spinner">
          <div class="spinner-ring"></div>
          <span>{{ currentMessage }}</span>
        </div>
      </div>

      <!-- Results -->
      <div v-if="phase === 'results' && cascadeResult" class="cascade-results">

        <!-- Time-series chart -->
        <div class="result-card">
          <div class="result-card-title">Community Sentiment Across Phases</div>
          <div class="chart-container">
            <svg ref="chartSvg" class="cascade-chart" :viewBox="`0 0 ${chartW} ${chartH}`" preserveAspectRatio="xMidYMid meet"></svg>
          </div>
          <!-- Legend -->
          <div class="chart-legend">
            <div v-for="community in chartCommunities" :key="community" class="legend-item">
              <span class="legend-dot" :style="{ background: communityColor(community) }"></span>
              <span class="legend-label">{{ community }}</span>
            </div>
          </div>
        </div>

        <!-- Delta table -->
        <div class="result-card">
          <div class="result-card-title">Community Sentiment Table</div>
          <div class="delta-table-wrap">
            <table class="delta-table">
              <thead>
                <tr>
                  <th>Community</th>
                  <th v-for="(p, i) in phases" :key="i">{{ p.label }}</th>
                  <th>Net Shift</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="community in chartCommunities" :key="community">
                  <td class="community-cell">{{ community }}</td>
                  <td v-for="(p, i) in phases" :key="i" :class="scoreCell(getPhaseScore(i, community))">
                    {{ getPhaseScore(i, community)?.toFixed(2) ?? '—' }}
                  </td>
                  <td :class="deltaCell(cascadeResult.net_shifts?.[community])">
                    <span class="delta-value">
                      {{ formatDelta(cascadeResult.net_shifts?.[community]) }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div class="delta-interpretation">
            {{ interpretCascade() }}
          </div>
        </div>

        <!-- CTAs -->
        <div class="result-ctas">
          <button class="cta-btn secondary" @click="resetCascade">New cascade</button>
        </div>
      </div>

      <!-- Error -->
      <div v-if="error" class="cascade-error">
        <p>{{ error }}</p>
        <button class="cta-btn secondary" @click="resetCascade">Try again</button>
      </div>

    </div>
  </div>
</template>

<script setup>
import { ref, computed, nextTick, watch } from 'vue'

const baseScenario = ref('')
const phases = ref([
  { label: 'Baseline', event_description: '' },
  { label: 'After media coverage', event_description: '' },
])
const phase = ref('build') // build | running | results
const currentMessage = ref('')
const currentPhaseIndex = ref(-1)
const phaseResults = ref({})
const cascadeResult = ref(null)
const error = ref(null)
const chartSvg = ref(null)

const chartW = 700
const chartH = 280

const HELIX_COMMUNITIES = ['Individual Contributor', 'Senior Lead IC', 'Manager', 'Senior Manager Director', 'Executive']
const COMMUNITY_COLORS = {
  'Individual Contributor': '#4a90d9',
  'Senior Lead IC': '#7b6fda',
  'Manager': '#e8a03a',
  'Senior Manager Director': '#4caf7d',
  'Executive': '#e85d26',
}

const canRun = computed(() => {
  return baseScenario.value.trim().length > 0 && phases.value.length >= 1
})

const chartCommunities = computed(() => {
  if (!cascadeResult.value) return HELIX_COMMUNITIES
  const phaseData = cascadeResult.value.phases || []
  if (!phaseData.length) return HELIX_COMMUNITIES
  return Object.keys(phaseData[0].community_scores || {}).filter(c => HELIX_COMMUNITIES.includes(c))
})

function addPhase() {
  if (phases.value.length < 3) {
    phases.value.push({ label: `Phase ${phases.value.length + 1}`, event_description: '' })
  }
}

function removePhase(index) {
  phases.value.splice(index, 1)
}

function communityColor(community) {
  return COMMUNITY_COLORS[community] || '#888'
}

function communityShort(community) {
  const parts = community.split(' ')
  return parts.map(p => p[0]).join('')
}

function phaseStatusClass(i) {
  if (i < currentPhaseIndex.value) return 'status-done'
  if (i === currentPhaseIndex.value) return 'status-active'
  return 'status-pending'
}

function phaseStatusLabel(i) {
  if (i < currentPhaseIndex.value) return 'Complete'
  if (i === currentPhaseIndex.value) return 'Running…'
  return 'Waiting'
}

function phaseBarWidth(i) {
  if (i < currentPhaseIndex.value) return '100%'
  if (i === currentPhaseIndex.value) return '50%'
  return '0%'
}

function getPhaseScore(phaseIdx, community) {
  const result = phaseResults.value[phaseIdx]
  if (!result) return null
  return result.community_scores?.[community]?.mean ?? null
}

function scoreChipClass(mean) {
  if (!mean) return ''
  if (mean >= 3.5) return 'chip-positive'
  if (mean >= 2.5) return 'chip-mixed'
  return 'chip-negative'
}

function scoreCell(score) {
  if (!score) return ''
  if (score >= 3.5) return 'cell-positive'
  if (score >= 2.5) return 'cell-mixed'
  return 'cell-negative'
}

function deltaCell(delta) {
  if (!delta) return ''
  if (delta > 0.1) return 'cell-positive'
  if (delta < -0.1) return 'cell-negative'
  return ''
}

function formatDelta(delta) {
  if (delta == null) return '—'
  const sign = delta >= 0 ? '+' : ''
  return `${sign}${delta.toFixed(2)}`
}

function interpretCascade() {
  if (!cascadeResult.value?.net_shifts) return ''
  const shifts = cascadeResult.value.net_shifts
  const entries = Object.entries(shifts)
  if (!entries.length) return ''

  const [biggestCommunity, biggestDelta] = entries.reduce(
    (max, [c, d]) => Math.abs(d) > Math.abs(max[1]) ? [c, d] : max,
    entries[0]
  )

  const direction = biggestDelta < 0 ? 'declined' : 'improved'
  return `${biggestCommunity} showed the largest shift: ${formatDelta(biggestDelta)} points across all phases.`
}

async function startCascade() {
  phase.value = 'running'
  error.value = null
  cascadeResult.value = null
  phaseResults.value = {}
  currentPhaseIndex.value = 0
  currentMessage.value = 'Starting Phase 1…'

  try {
    const response = await fetch('/api/cascade', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        base_scenario: baseScenario.value,
        phases: phases.value.map(p => ({ label: p.label, event_description: p.event_description })),
        project_id: `cascade_${Date.now()}`,
        population_size: 50,
      }),
    })

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })

      const lines = buffer.split('\n')
      buffer = lines.pop()

      for (const line of lines) {
        if (!line.startsWith('data: ')) continue
        const raw = line.slice(6).trim()
        if (!raw || raw === '{"done": true}') continue

        try {
          const evt = JSON.parse(raw)
          handleCascadeEvent(evt)
        } catch {}
      }
    }
  } catch (err) {
    error.value = 'Connection error. Please try again.'
    phase.value = 'build'
  }
}

function handleCascadeEvent(evt) {
  if (evt.done) return

  switch (evt.event) {
    case 'phase_start':
      currentPhaseIndex.value = evt.phase_num - 1
      currentMessage.value = `Running Phase ${evt.phase_num}: ${evt.phase_label}…`
      break

    case 'phase_complete':
      phaseResults.value[evt.phase_num - 1] = {
        phase_label: evt.phase_label,
        community_scores: evt.community_scores,
      }
      currentPhaseIndex.value = evt.phase_num
      break

    case 'cascade_complete':
      cascadeResult.value = evt
      phase.value = 'results'
      nextTick(() => drawChart())
      break

    case 'error':
      error.value = evt.message
      phase.value = 'build'
      break
  }
}

function drawChart() {
  const svg = chartSvg.value
  if (!svg || !cascadeResult.value) return

  const phaseData = cascadeResult.value.phases || []
  const communities = chartCommunities.value
  const numPhases = phaseData.length

  if (!numPhases) return

  const margin = { top: 20, right: 20, bottom: 40, left: 45 }
  const width = chartW - margin.left - margin.right
  const height = chartH - margin.top - margin.bottom

  // Clear
  svg.innerHTML = ''

  // Create group
  const g = document.createElementNS('http://www.w3.org/2000/svg', 'g')
  g.setAttribute('transform', `translate(${margin.left},${margin.top})`)
  svg.appendChild(g)

  // Scales (manual)
  const xStep = width / (numPhases - 1 || 1)
  const yMin = 1, yMax = 5
  const yScale = (v) => height - ((v - yMin) / (yMax - yMin)) * height

  // Y gridlines
  for (let y = 1; y <= 5; y++) {
    const line = document.createElementNS('http://www.w3.org/2000/svg', 'line')
    line.setAttribute('x1', 0)
    line.setAttribute('x2', width)
    line.setAttribute('y1', yScale(y))
    line.setAttribute('y2', yScale(y))
    line.setAttribute('stroke', 'rgba(255,255,255,0.08)')
    line.setAttribute('stroke-dasharray', '4,4')
    g.appendChild(line)

    const label = document.createElementNS('http://www.w3.org/2000/svg', 'text')
    label.setAttribute('x', -8)
    label.setAttribute('y', yScale(y) + 4)
    label.setAttribute('text-anchor', 'end')
    label.setAttribute('fill', 'rgba(255,255,255,0.35)')
    label.setAttribute('font-size', '10')
    label.textContent = y.toFixed(0)
    g.appendChild(label)
  }

  // X axis labels (phase names)
  phaseData.forEach((pd, i) => {
    const x = i * xStep
    const label = document.createElementNS('http://www.w3.org/2000/svg', 'text')
    label.setAttribute('x', x)
    label.setAttribute('y', height + 28)
    label.setAttribute('text-anchor', 'middle')
    label.setAttribute('fill', 'rgba(255,255,255,0.5)')
    label.setAttribute('font-size', '10')
    const shortLabel = pd.phase_label?.slice(0, 16) + (pd.phase_label?.length > 16 ? '…' : '')
    label.textContent = shortLabel
    g.appendChild(label)
  })

  // Lines per community
  communities.forEach(community => {
    const points = phaseData.map((pd, i) => {
      const mean = pd.community_scores?.[community]?.mean
      if (mean == null) return null
      return [i * xStep, yScale(mean)]
    }).filter(Boolean)

    if (points.length < 2) return

    const color = communityColor(community)

    // Line
    const path = document.createElementNS('http://www.w3.org/2000/svg', 'polyline')
    path.setAttribute('points', points.map(p => p.join(',')).join(' '))
    path.setAttribute('fill', 'none')
    path.setAttribute('stroke', color)
    path.setAttribute('stroke-width', '2')
    path.setAttribute('opacity', '0.85')
    g.appendChild(path)

    // Dots
    points.forEach(([x, y]) => {
      const circle = document.createElementNS('http://www.w3.org/2000/svg', 'circle')
      circle.setAttribute('cx', x)
      circle.setAttribute('cy', y)
      circle.setAttribute('r', '4')
      circle.setAttribute('fill', color)
      g.appendChild(circle)
    })
  })
}

function resetCascade() {
  phase.value = 'build'
  cascadeResult.value = null
  phaseResults.value = {}
  error.value = null
  currentPhaseIndex.value = -1
}
</script>

<style scoped>
.cascade-page {
  max-width: 860px;
  margin: 0 auto;
  padding: 1rem 0 3rem;
}

.cascade-container {
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
}

.cascade-header {
  text-align: center;
  padding: 1rem 0 0.5rem;
}

.cascade-badge {
  display: inline-block;
  background: rgba(116, 111, 218, 0.15);
  color: #7b6fda;
  font-size: 0.8125rem;
  font-weight: 600;
  letter-spacing: 0.06em;
  padding: 0.3rem 0.75rem;
  border-radius: 100px;
  margin-bottom: 0.75rem;
}

.cascade-title {
  font-size: 1.875rem;
  font-weight: 700;
  color: var(--text);
  letter-spacing: -0.02em;
  margin-bottom: 0.5rem;
}

.cascade-sub {
  color: var(--text3);
  font-size: 0.9rem;
  max-width: 580px;
  margin: 0 auto;
  line-height: 1.6;
}

/* Builder */
.cascade-builder {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.builder-section {
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 1.25rem 1.5rem;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.builder-label {
  font-size: 0.75rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--text3);
}

.builder-textarea {
  width: 100%;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 8px;
  color: var(--text);
  font-family: inherit;
  font-size: 0.9375rem;
  line-height: 1.6;
  padding: 0.875rem 1rem;
  resize: vertical;
  transition: border-color 0.15s;
}

.builder-textarea:focus {
  outline: none;
  border-color: #7b6fda;
}

/* Phases */
.phases-section {
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 1.25rem 1.5rem;
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.phases-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.add-phase-btn {
  background: none;
  border: 1px solid var(--border);
  color: var(--text3);
  font-size: 0.8125rem;
  font-weight: 500;
  padding: 0.3rem 0.75rem;
  border-radius: 6px;
  cursor: pointer;
  transition: border-color 0.15s, color 0.15s;
}

.add-phase-btn:hover {
  border-color: #7b6fda;
  color: #7b6fda;
}

.phases-list {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.phase-card {
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 1rem 1.125rem;
  display: flex;
  flex-direction: column;
  gap: 0.625rem;
}

.phase-header {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.phase-number {
  font-size: 0.75rem;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: #7b6fda;
  text-transform: uppercase;
  flex-shrink: 0;
  min-width: 52px;
}

.phase-label-input {
  flex: 1;
  background: transparent;
  border: none;
  border-bottom: 1px solid var(--border);
  color: var(--text);
  font-family: inherit;
  font-size: 0.9375rem;
  font-weight: 500;
  padding: 0.25rem 0;
  outline: none;
  transition: border-color 0.15s;
}

.phase-label-input:focus {
  border-bottom-color: #7b6fda;
}

.remove-phase-btn {
  background: none;
  border: none;
  color: var(--text3);
  font-size: 1.125rem;
  cursor: pointer;
  padding: 0 0.25rem;
  line-height: 1;
}

.phase-event-label {
  font-size: 0.75rem;
  color: var(--text3);
}

.phase-event-input {
  width: 100%;
  background: transparent;
  border: 1px solid var(--border);
  border-radius: 6px;
  color: var(--text);
  font-family: inherit;
  font-size: 0.875rem;
  line-height: 1.55;
  padding: 0.625rem 0.875rem;
  resize: vertical;
  outline: none;
  transition: border-color 0.15s;
}

.phase-event-input:focus {
  border-color: #7b6fda;
}

.phase-baseline-note {
  font-size: 0.8125rem;
  color: var(--text3);
  font-style: italic;
}

.run-cascade-btn {
  background: #7b6fda;
  color: #fff;
  border: none;
  border-radius: 8px;
  font-size: 1rem;
  font-weight: 600;
  padding: 0.875rem 2rem;
  cursor: pointer;
  transition: opacity 0.15s;
  align-self: flex-end;
}

.run-cascade-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.run-cascade-btn:not(:disabled):hover {
  opacity: 0.88;
}

/* Running */
.cascade-running {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.running-header {
  text-align: center;
}

.running-title {
  font-size: 1.125rem;
  font-weight: 700;
  color: var(--text);
}

.running-sub {
  font-size: 0.875rem;
  color: var(--text3);
  margin-top: 0.25rem;
}

.phase-progress-list {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.phase-progress-item {
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: 8px;
  padding: 0.875rem 1.125rem;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.pp-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.pp-label {
  font-size: 0.875rem;
  font-weight: 500;
  color: var(--text2);
}

.pp-status {
  font-size: 0.75rem;
  font-weight: 600;
}

.status-pending { color: var(--text3); }
.status-active { color: #7b6fda; }
.status-done { color: #4caf7d; }

.pp-bar {
  height: 3px;
  background: var(--border);
  border-radius: 2px;
  overflow: hidden;
}

.pp-bar-fill {
  height: 100%;
  border-radius: 2px;
  transition: width 0.4s ease;
}

.pp-bar-fill.status-active { background: #7b6fda; }
.pp-bar-fill.status-done { background: #4caf7d; }
.pp-bar-fill.status-pending { background: transparent; }

.pp-scores {
  display: flex;
  gap: 0.4rem;
  flex-wrap: wrap;
}

.pp-score-chip {
  font-size: 0.75rem;
  font-weight: 600;
  padding: 0.15rem 0.5rem;
  border-radius: 4px;
}

.chip-positive { background: rgba(76, 175, 125, 0.15); color: #4caf7d; }
.chip-mixed { background: rgba(232, 160, 58, 0.15); color: #e8a03a; }
.chip-negative { background: rgba(200, 80, 80, 0.15); color: #c85050; }

.running-spinner {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.75rem;
  padding: 0.5rem;
  font-size: 0.875rem;
  color: var(--text3);
}

.spinner-ring {
  width: 20px;
  height: 20px;
  border: 2px solid var(--border);
  border-top-color: #7b6fda;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin { to { transform: rotate(360deg); } }

/* Results */
.cascade-results {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.result-card {
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 1.5rem;
}

.result-card-title {
  font-size: 0.75rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--text3);
  margin-bottom: 1.25rem;
}

.chart-container {
  width: 100%;
  aspect-ratio: 700 / 280;
}

.cascade-chart {
  width: 100%;
  height: 100%;
}

.chart-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem 1.25rem;
  margin-top: 1rem;
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 0.4rem;
}

.legend-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  flex-shrink: 0;
}

.legend-label {
  font-size: 0.8125rem;
  color: var(--text2);
}

/* Delta table */
.delta-table-wrap {
  overflow-x: auto;
}

.delta-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.875rem;
}

.delta-table th {
  text-align: left;
  padding: 0.5rem 0.75rem;
  color: var(--text3);
  font-size: 0.75rem;
  font-weight: 600;
  letter-spacing: 0.04em;
  border-bottom: 1px solid var(--border);
}

.delta-table td {
  padding: 0.625rem 0.75rem;
  border-bottom: 0.5px solid var(--border);
  color: var(--text2);
}

.delta-table tr:last-child td {
  border-bottom: none;
}

.community-cell {
  font-weight: 500;
  color: var(--text) !important;
}

.cell-positive { color: #4caf7d !important; }
.cell-mixed { color: #e8a03a !important; }
.cell-negative { color: #c85050 !important; }

.delta-value {
  font-weight: 700;
}

.delta-interpretation {
  margin-top: 1rem;
  font-size: 0.875rem;
  color: var(--text3);
  font-style: italic;
}

/* CTAs */
.result-ctas {
  display: flex;
  gap: 0.75rem;
}

.cta-btn {
  padding: 0.75rem 1.5rem;
  border-radius: 8px;
  font-size: 0.9375rem;
  font-weight: 600;
  cursor: pointer;
  border: none;
  transition: opacity 0.15s;
  text-decoration: none;
}

.cta-btn.secondary {
  background: var(--surface);
  border: 1px solid var(--border);
  color: var(--text2);
}

.cta-btn:hover { opacity: 0.85; }

/* Error */
.cascade-error {
  background: rgba(200, 80, 80, 0.1);
  border: 1px solid rgba(200, 80, 80, 0.3);
  border-radius: 8px;
  padding: 1.25rem;
  color: #c85050;
  display: flex;
  align-items: center;
  gap: 1rem;
}
</style>
