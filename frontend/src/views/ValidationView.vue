<template>
  <div class="validate-page">
    <div class="validate-container">

      <!-- Header -->
      <div class="validate-header">
        <div class="validate-badge">✓ Validation Mode</div>
        <h1 class="validate-title">Back-test against real-world outcomes</h1>
        <p class="validate-sub">Select a benchmark with known real outcomes. Fortarisville runs a simulation on the same scenario and compares predicted vs actual community sentiment.</p>
      </div>

      <!-- Step 1: Benchmark selection -->
      <div v-if="phase === 'select'" class="benchmarks-grid">
        <div v-if="loading" class="loading-row">
          <div class="spinner-ring"></div>
          <span>Loading benchmarks…</span>
        </div>
        <div
          v-for="bm in benchmarks"
          :key="bm.id"
          class="benchmark-card"
          @click="selectBenchmark(bm)"
        >
          <div class="bm-category">{{ bm.category }}</div>
          <h3 class="bm-title">{{ bm.title }}</h3>
          <p class="bm-desc">{{ bm.description }}</p>
          <div class="bm-meta">
            <span class="bm-date">{{ bm.date }}</span>
            <span class="bm-source">{{ bm.data_source }}</span>
          </div>
          <div class="bm-scenario">
            <span class="scenario-label">Scenario excerpt:</span>
            <span class="scenario-text">{{ bm.scenario_text?.slice(0, 180) }}…</span>
          </div>
          <div class="bm-cta">Run Validation →</div>
        </div>
      </div>

      <!-- Step 2: Running simulation -->
      <div v-if="phase === 'running'" class="validate-running">
        <div class="running-info">
          <div class="running-benchmark">{{ selectedBenchmark?.title }}</div>
          <div class="running-message">{{ runningMessage }}</div>
        </div>
        <div class="running-progress">
          <div class="progress-bar">
            <div class="progress-bar-fill" :style="{ width: progress + '%' }"></div>
          </div>
          <span class="progress-label">{{ progress }}%</span>
        </div>
        <div class="running-spinner-row">
          <div class="spinner-ring"></div>
          <span>Simulating community responses…</span>
        </div>
      </div>

      <!-- Step 3: Results -->
      <div v-if="phase === 'results' && comparison" class="validate-results">

        <!-- Benchmark info -->
        <div class="result-card bm-context">
          <div class="bm-context-title">{{ selectedBenchmark?.title }}</div>
          <div class="bm-context-meta">{{ selectedBenchmark?.date }} · {{ selectedBenchmark?.data_source }}</div>
        </div>

        <!-- Accuracy banner -->
        <div class="accuracy-banner" :class="accuracyClass">
          <div class="accuracy-score">{{ comparison.accuracy_pct }}%</div>
          <div class="accuracy-info">
            <div class="accuracy-label">Simulation accuracy</div>
            <div class="accuracy-summary">{{ comparison.summary }}</div>
          </div>
          <div class="accuracy-mae">MAE {{ comparison.overall_mae }}</div>
        </div>

        <!-- Comparison table -->
        <div class="result-card">
          <div class="result-card-title">Community Comparison</div>
          <div class="comparison-table-wrap">
            <table class="comparison-table">
              <thead>
                <tr>
                  <th>Community</th>
                  <th>Predicted SSR</th>
                  <th>Actual</th>
                  <th>Δ</th>
                  <th>Match</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in comparison.communities" :key="row.community">
                  <td class="community-cell">{{ row.community }}</td>
                  <td class="score-cell">{{ row.predicted_mean?.toFixed(2) }}</td>
                  <td class="score-cell actual">{{ row.actual_mean?.toFixed(2) }}</td>
                  <td :class="deltaClass(row.mae)">{{ row.mae?.toFixed(2) }}</td>
                  <td>
                    <span class="match-badge" :class="matchBandClass(row.match_band)">
                      {{ row.match_band }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- Download note -->
        <div class="download-note">
          Use browser screenshot or print-to-PDF to capture this table for case study slides.
        </div>

        <!-- CTAs -->
        <div class="result-ctas">
          <button class="cta-btn secondary" @click="resetValidation">Back to benchmarks</button>
        </div>
      </div>

      <!-- Error -->
      <div v-if="error" class="validate-error">
        <p>{{ error }}</p>
        <button class="cta-btn secondary" @click="resetValidation">Try again</button>
      </div>

    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'

const phase = ref('select')
const benchmarks = ref([])
const selectedBenchmark = ref(null)
const loading = ref(false)
const runningMessage = ref('Initialising…')
const progress = ref(0)
const comparison = ref(null)
const error = ref(null)

const accuracyClass = computed(() => {
  if (!comparison.value) return ''
  const pct = comparison.value.accuracy_pct
  if (pct >= 80) return 'accuracy-high'
  if (pct >= 50) return 'accuracy-medium'
  return 'accuracy-low'
})

onMounted(loadBenchmarks)

async function loadBenchmarks() {
  loading.value = true
  try {
    const res = await fetch('/api/benchmarks')
    const data = await res.json()
    benchmarks.value = data.benchmarks || []
  } catch (err) {
    error.value = 'Could not load benchmarks.'
  } finally {
    loading.value = false
  }
}

async function selectBenchmark(bm) {
  selectedBenchmark.value = bm
  phase.value = 'running'
  error.value = null
  progress.value = 10
  runningMessage.value = 'Loading benchmark scenario…'

  try {
    // Load full benchmark data
    const fullBm = await fetch(`/api/benchmarks/${bm.id}`).then(r => r.json())

    progress.value = 25
    runningMessage.value = 'Running simulation on benchmark scenario…'

    // Run a quick direct simulation (no project needed)
    const simResult = await runBenchmarkSimulation(fullBm)

    progress.value = 80
    runningMessage.value = 'Comparing against real outcomes…'

    // Compare results
    const compareRes = await fetch(`/api/benchmarks/${bm.id}/compare`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ simulation_community_scores: simResult }),
    })

    comparison.value = await compareRes.json()
    progress.value = 100
    phase.value = 'results'
  } catch (err) {
    error.value = `Validation failed: ${err.message}`
    phase.value = 'select'
  }
}

async function runBenchmarkSimulation(benchmark) {
  // Run a quick-scan-style simulation using the benchmark scenario
  // Returns community_scores in the format expected by the comparator

  const response = await fetch('/api/quickscan', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      brief: benchmark.scenario_text,
      category: benchmark.category || 'General',
    }),
  })

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  const segmentScores = {}  // segment_id -> {scores: [], role: str}
  const segmentNames = {}

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })

    const lines = buffer.split('\n')
    buffer = lines.pop()

    for (const line of lines) {
      if (!line.startsWith('data: ')) continue
      const raw = line.slice(6).trim()
      if (!raw) continue
      try {
        const evt = JSON.parse(raw)
        if (evt.event === 'response') {
          const segId = evt.segment_id
          if (!segmentScores[segId]) segmentScores[segId] = []
          segmentScores[segId].push(evt.score / 20) // convert 0-100 to 1-5 scale
          segmentNames[segId] = evt.segment_name
        }
        if (evt.event === 'status') {
          runningMessage.value = evt.message
        }
      } catch {}
    }
  }

  // Map segment scores to community scores
  // Use display name to community mapping from segment IDs
  const SEGMENT_TO_COMMUNITY = {
    '101': 'Leading Lifestyles', '102': 'Leading Lifestyles', '103': 'Leading Lifestyles',
    '104': 'Leading Lifestyles', '105': 'Leading Lifestyles', '109': 'Leading Lifestyles',
    '201': 'Metrotechs', '202': 'Metrotechs', '203': 'Metrotechs', '204': 'Metrotechs',
    '301': 'Aspirationals', '302': 'Aspirationals', '303': 'Aspirationals', '304': 'Aspirationals',
    '401': 'Hearth and Home', '402': 'Hearth and Home', '404': 'Hearth and Home', '407': 'Hearth and Home',
    '501': 'Doing Fine', '502': 'Doing Fine', '503': 'Doing Fine', '504': 'Doing Fine', '508': 'Doing Fine',
    '601': 'Fair Go', '602': 'Fair Go', '607': 'Fair Go',
  }

  const communityScores = {}
  for (const [segId, scores] of Object.entries(segmentScores)) {
    const community = SEGMENT_TO_COMMUNITY[segId]
    if (!community) continue
    if (!communityScores[community]) communityScores[community] = []
    communityScores[community].push(...scores)
  }

  // Aggregate per community
  const result = {}
  for (const [community, scores] of Object.entries(communityScores)) {
    const mean = scores.reduce((a, b) => a + b, 0) / scores.length
    const pctPositive = scores.filter(s => s >= 3.5).length / scores.length * 100
    const pctNegative = scores.filter(s => s < 2.5).length / scores.length * 100
    result[community] = {
      mean: Math.round(mean * 100) / 100,
      pct_positive: Math.round(pctPositive),
      pct_negative: Math.round(pctNegative),
      count: scores.length,
    }
  }

  return result
}

function deltaClass(mae) {
  if (mae < 0.5) return 'delta-good'
  if (mae <= 1.0) return 'delta-ok'
  return 'delta-bad'
}

function matchBandClass(band) {
  if (band === 'Strong match') return 'band-strong'
  if (band === 'Directional') return 'band-directional'
  return 'band-divergent'
}

function resetValidation() {
  phase.value = 'select'
  comparison.value = null
  selectedBenchmark.value = null
  error.value = null
  progress.value = 0
}
</script>

<style scoped>
.validate-page {
  max-width: 860px;
  margin: 0 auto;
  padding: 1rem 0 3rem;
}

.validate-container {
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
}

.validate-header {
  text-align: center;
  padding: 1rem 0 0.5rem;
}

.validate-badge {
  display: inline-block;
  background: rgba(76, 175, 125, 0.15);
  color: #4caf7d;
  font-size: 0.8125rem;
  font-weight: 600;
  letter-spacing: 0.06em;
  padding: 0.3rem 0.75rem;
  border-radius: 100px;
  margin-bottom: 0.75rem;
}

.validate-title {
  font-size: 1.875rem;
  font-weight: 700;
  color: var(--text);
  letter-spacing: -0.02em;
  margin-bottom: 0.5rem;
}

.validate-sub {
  color: var(--text3);
  font-size: 0.9rem;
  max-width: 580px;
  margin: 0 auto;
  line-height: 1.6;
}

/* Benchmark grid */
.benchmarks-grid {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.loading-row {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.75rem;
  padding: 2rem;
  color: var(--text3);
  font-size: 0.875rem;
}

.benchmark-card {
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 1.5rem;
  cursor: pointer;
  transition: border-color 0.15s, transform 0.12s, box-shadow 0.15s;
  display: flex;
  flex-direction: column;
  gap: 0.625rem;
}

.benchmark-card:hover {
  border-color: #4caf7d;
  transform: translateY(-2px);
  box-shadow: var(--shadow);
}

.bm-category {
  font-size: 0.75rem;
  font-weight: 600;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #4caf7d;
}

.bm-title {
  font-size: 1.125rem;
  font-weight: 700;
  color: var(--text);
  margin: 0;
}

.bm-desc {
  font-size: 0.875rem;
  color: var(--text2);
  line-height: 1.55;
}

.bm-meta {
  display: flex;
  gap: 1rem;
  font-size: 0.75rem;
  color: var(--text3);
}

.bm-scenario {
  background: var(--bg);
  border: 0.5px solid var(--border);
  border-radius: 6px;
  padding: 0.75rem 1rem;
  font-size: 0.8125rem;
}

.scenario-label {
  color: var(--text3);
  margin-right: 0.4rem;
}

.scenario-text {
  color: var(--text2);
  font-style: italic;
}

.bm-cta {
  font-size: 0.875rem;
  font-weight: 600;
  color: #4caf7d;
  margin-top: 0.25rem;
}

/* Running */
.validate-running {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 2rem;
  align-items: center;
  text-align: center;
}

.running-info {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
}

.running-benchmark {
  font-size: 1rem;
  font-weight: 600;
  color: var(--text);
}

.running-message {
  font-size: 0.875rem;
  color: var(--text3);
}

.running-progress {
  width: 100%;
  max-width: 400px;
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.progress-bar {
  flex: 1;
  height: 4px;
  background: var(--border);
  border-radius: 2px;
  overflow: hidden;
}

.progress-bar-fill {
  height: 100%;
  background: #4caf7d;
  border-radius: 2px;
  transition: width 0.4s ease;
}

.progress-label {
  font-size: 0.75rem;
  color: var(--text3);
  min-width: 3ch;
  text-align: right;
}

.running-spinner-row {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  font-size: 0.875rem;
  color: var(--text3);
}

.spinner-ring {
  width: 20px;
  height: 20px;
  border: 2px solid var(--border);
  border-top-color: #4caf7d;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin { to { transform: rotate(360deg); } }

/* Results */
.validate-results {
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

.bm-context { padding: 1rem 1.5rem; }

.bm-context-title {
  font-size: 1rem;
  font-weight: 600;
  color: var(--text);
}

.bm-context-meta {
  font-size: 0.8125rem;
  color: var(--text3);
  margin-top: 0.25rem;
}

/* Accuracy banner */
.accuracy-banner {
  display: flex;
  align-items: center;
  gap: 1.5rem;
  padding: 1.5rem 1.75rem;
  border-radius: var(--radius-lg);
  border: 1px solid;
}

.accuracy-high {
  background: rgba(76, 175, 125, 0.08);
  border-color: rgba(76, 175, 125, 0.3);
}

.accuracy-medium {
  background: rgba(232, 160, 58, 0.08);
  border-color: rgba(232, 160, 58, 0.3);
}

.accuracy-low {
  background: rgba(200, 80, 80, 0.08);
  border-color: rgba(200, 80, 80, 0.3);
}

.accuracy-score {
  font-size: 2.5rem;
  font-weight: 700;
  flex-shrink: 0;
}

.accuracy-high .accuracy-score { color: #4caf7d; }
.accuracy-medium .accuracy-score { color: #e8a03a; }
.accuracy-low .accuracy-score { color: #c85050; }

.accuracy-info {
  flex: 1;
}

.accuracy-label {
  font-size: 0.75rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--text3);
  margin-bottom: 0.3rem;
}

.accuracy-summary {
  font-size: 0.9rem;
  color: var(--text2);
  line-height: 1.5;
}

.accuracy-mae {
  font-size: 0.875rem;
  color: var(--text3);
  flex-shrink: 0;
}

/* Comparison table */
.comparison-table-wrap {
  overflow-x: auto;
}

.comparison-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.875rem;
}

.comparison-table th {
  text-align: left;
  padding: 0.5rem 0.75rem;
  color: var(--text3);
  font-size: 0.75rem;
  font-weight: 600;
  letter-spacing: 0.04em;
  border-bottom: 1px solid var(--border);
}

.comparison-table td {
  padding: 0.75rem;
  border-bottom: 0.5px solid var(--border);
  color: var(--text2);
}

.comparison-table tr:last-child td { border-bottom: none; }

.community-cell {
  font-weight: 500;
  color: var(--text) !important;
}

.score-cell {
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.score-cell.actual { color: var(--text3) !important; }

.delta-good { color: #4caf7d !important; font-weight: 600; }
.delta-ok { color: #e8a03a !important; font-weight: 600; }
.delta-bad { color: #c85050 !important; font-weight: 600; }

.match-badge {
  font-size: 0.75rem;
  font-weight: 600;
  padding: 0.2rem 0.6rem;
  border-radius: 4px;
  white-space: nowrap;
}

.band-strong { background: rgba(76, 175, 125, 0.15); color: #4caf7d; }
.band-directional { background: rgba(232, 160, 58, 0.15); color: #e8a03a; }
.band-divergent { background: rgba(200, 80, 80, 0.15); color: #c85050; }

.download-note {
  font-size: 0.8125rem;
  color: var(--text3);
  font-style: italic;
  text-align: center;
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
}

.cta-btn.secondary {
  background: var(--surface);
  border: 1px solid var(--border);
  color: var(--text2);
}

.cta-btn:hover { opacity: 0.85; }

/* Error */
.validate-error {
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
