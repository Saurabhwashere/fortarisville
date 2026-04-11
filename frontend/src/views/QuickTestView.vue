<template>
  <div class="quickscan-page">
    <div class="qs-container">

      <!-- Header -->
      <div class="qs-header">
        <div class="qs-badge">⚡ Quick Test</div>
        <h1 class="qs-title">First directional read in 60 seconds</h1>
        <p class="qs-sub">Describe the decision or change you're considering. AI selects 5 employee segments, runs 15 synthetic responses, and generates directional bullets + discussion questions.</p>
      </div>

      <!-- Input phase -->
      <div v-if="phase === 'input'" class="qs-input-card">
        <textarea
          v-model="brief"
          class="qs-textarea"
          placeholder="Describe the decision or change you're considering…

e.g. 'We are thinking about moving to a 4-day work week. How would employees react and what concerns should we address?'"
          rows="6"
        ></textarea>
        <div class="qs-input-footer">
          <select v-model="category" class="qs-category">
            <option value="General">General</option>
            <option value="Work Arrangements">Work Arrangements</option>
            <option value="Compensation & Benefits">Compensation &amp; Benefits</option>
            <option value="Team Structure">Team Structure</option>
            <option value="HR Policy">HR Policy</option>
            <option value="Technology & Tools">Technology &amp; Tools</option>
            <option value="Strategy & Direction">Strategy &amp; Direction</option>
          </select>
          <button class="qs-scan-btn" :disabled="!brief.trim()" @click="startScan">
            Test in 60 seconds →
          </button>
        </div>
      </div>

      <!-- Running phase -->
      <div v-if="phase === 'running'" class="qs-running">

        <!-- Progress steps -->
        <div class="qs-progress-steps">
          <div class="qs-step" :class="stepClass('selecting_segments')">
            <span class="step-dot"></span>
            <span class="step-label">Selecting segments</span>
          </div>
          <div class="qs-step-line"></div>
          <div class="qs-step" :class="stepClass('simulating')">
            <span class="step-dot"></span>
            <span class="step-label">Simulating 15 respondents</span>
          </div>
          <div class="qs-step-line"></div>
          <div class="qs-step" :class="stepClass('generating')">
            <span class="step-dot"></span>
            <span class="step-label">Generating insights</span>
          </div>
        </div>

        <!-- Segments selected -->
        <div v-if="segmentsSelected.length" class="qs-segments-row">
          <span class="qs-segments-label">Segments:</span>
          <div class="qs-segments">
            <span
              v-for="seg in segmentsSelected"
              :key="seg.id"
              class="seg-badge"
              :class="'role-' + seg.role_type"
            >{{ seg.id }}</span>
          </div>
        </div>

        <!-- Live feed -->
        <div v-if="liveFeed.length" class="qs-live-feed">
          <div v-for="(item, i) in liveFeed.slice(-6)" :key="i" class="feed-item">
            <span class="feed-seg">{{ item.segment_name }}</span>
            <span class="feed-score" :class="scoreClass(item.score)">{{ item.score }}%</span>
            <span class="feed-text">{{ item.response_text?.slice(0, 120) }}…</span>
          </div>
        </div>

        <div class="qs-spinner">
          <div class="spinner-ring"></div>
          <span class="spinner-label">{{ currentMessage }}</span>
        </div>
      </div>

      <!-- Results phase -->
      <div v-if="phase === 'results' && result" class="qs-results">

        <!-- Directional bullets -->
        <div class="result-section">
          <div class="result-section-title">3 Directional Bullets</div>
          <div class="bullets-list">
            <div v-for="(bullet, i) in result.bullets" :key="i" class="bullet-item">
              <span class="bullet-num">{{ i + 1 }}</span>
              <span class="bullet-text">{{ bullet }}</span>
              <button class="copy-btn" @click="copyText(bullet)" title="Copy">⎘</button>
            </div>
          </div>
        </div>

        <!-- Supporters / Resistors -->
        <div class="result-row">
          <div class="result-section half">
            <div class="result-section-title supporter-title">Likely Supporters</div>
            <div class="seg-chips">
              <span v-for="name in result.supporters" :key="name" class="seg-chip supporter">{{ name }}</span>
              <span v-if="!result.supporters?.length" class="no-data">None identified</span>
            </div>
          </div>
          <div class="result-section half">
            <div class="result-section-title resistor-title">Likely Resistors</div>
            <div class="seg-chips">
              <span v-for="name in result.resistors" :key="name" class="seg-chip resistor">{{ name }}</span>
              <span v-if="!result.resistors?.length" class="no-data">None identified</span>
            </div>
          </div>
        </div>

        <!-- Focus group questions -->
        <div class="result-section">
          <div class="result-section-title">5 Focus Group Questions</div>
          <div class="fgq-block">
            <div v-for="(q, i) in result.focus_group_questions" :key="i" class="fgq-item">
              <span class="fgq-num">{{ i + 1 }}.</span>
              <span class="fgq-text">{{ q }}</span>
            </div>
            <button class="copy-all-btn" @click="copyAllQuestions">Copy all questions</button>
          </div>
        </div>

        <!-- Segments used -->
        <div v-if="result.segments_used?.length" class="result-section segments-used-section">
          <div class="result-section-title">Segments Used</div>
          <div class="seg-used-list">
            <span v-for="seg in result.segments_used" :key="seg.id" class="seg-used-item" :class="'role-' + seg.role_type">
              {{ seg.name || seg.id }} ({{ seg.role_type }})
            </span>
          </div>
        </div>

        <!-- CTAs -->
        <div class="result-ctas">
          <router-link :to="{ path: '/wizard', query: { brief: brief } }" class="cta-btn primary">
            Run Pulse Survey →
          </router-link>
          <button class="cta-btn secondary" @click="resetScan">New test</button>
        </div>
      </div>

      <!-- Error -->
      <div v-if="error" class="qs-error">
        <p>{{ error }}</p>
        <button class="cta-btn secondary" @click="resetScan">Try again</button>
      </div>

    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
const brief = ref('')
const category = ref('General')

onMounted(() => {
  if (route.query.q) {
    brief.value = route.query.q
  }
})
const phase = ref('input') // input | running | results
const currentPhase = ref('')
const segmentsSelected = ref([])
const liveFeed = ref([])
const result = ref(null)
const error = ref(null)
const currentMessage = ref('Preparing…')

const stepClass = (stepName) => {
  const order = ['selecting_segments', 'simulating', 'generating']
  const current = order.indexOf(currentPhase.value)
  const target = order.indexOf(stepName)
  if (current > target) return 'step-done'
  if (current === target) return 'step-active'
  return 'step-pending'
}

const scoreClass = (score) => {
  if (score >= 65) return 'score-positive'
  if (score >= 40) return 'score-mixed'
  return 'score-negative'
}

async function startScan() {
  phase.value = 'running'
  error.value = null
  result.value = null
  segmentsSelected.value = []
  liveFeed.value = []
  currentPhase.value = 'selecting_segments'
  currentMessage.value = 'Selecting segments…'

  try {
    const response = await fetch('/api/quickscan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ brief: brief.value, category: category.value }),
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
          handleEvent(evt)
        } catch {}
      }
    }
  } catch (err) {
    error.value = 'Connection error. Please try again.'
    phase.value = 'input'
  }
}

function handleEvent(evt) {
  if (evt.done) return

  switch (evt.event) {
    case 'status':
      currentPhase.value = evt.phase
      currentMessage.value = evt.message
      break

    case 'segments_selected':
      segmentsSelected.value = evt.segments || []
      break

    case 'response':
      liveFeed.value.push({
        segment_name: evt.segment_name,
        score: evt.score,
        response_text: evt.response_text,
      })
      break

    case 'quickscan_result':
      result.value = evt
      phase.value = 'results'
      break

    case 'error':
      error.value = evt.message
      phase.value = 'input'
      break
  }
}

function resetScan() {
  phase.value = 'input'
  result.value = null
  error.value = null
  liveFeed.value = []
  segmentsSelected.value = []
}

function copyText(text) {
  navigator.clipboard.writeText(text).catch(() => {})
}

function copyAllQuestions() {
  const text = (result.value?.focus_group_questions || [])
    .map((q, i) => `${i + 1}. ${q}`)
    .join('\n')
  navigator.clipboard.writeText(text).catch(() => {})
}
</script>

<style scoped>
.quickscan-page {
  max-width: 800px;
  margin: 0 auto;
  padding: 1rem 0 3rem;
}

.qs-container {
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
}

.qs-header {
  text-align: center;
  padding: 1rem 0 0.5rem;
}

.qs-badge {
  display: inline-block;
  background: rgba(232, 93, 38, 0.15);
  color: var(--accent);
  font-size: 0.8125rem;
  font-weight: 600;
  letter-spacing: 0.06em;
  padding: 0.3rem 0.75rem;
  border-radius: 100px;
  margin-bottom: 0.75rem;
}

.qs-title {
  font-size: 1.875rem;
  font-weight: 700;
  color: var(--text);
  letter-spacing: -0.02em;
  margin-bottom: 0.5rem;
}

.qs-sub {
  color: var(--text3);
  font-size: 0.9rem;
  max-width: 580px;
  margin: 0 auto;
  line-height: 1.6;
}

/* Input card */
.qs-input-card {
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 1.5rem;
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.qs-textarea {
  width: 100%;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 8px;
  color: var(--text);
  font-family: inherit;
  font-size: 0.9375rem;
  line-height: 1.6;
  padding: 1rem;
  resize: vertical;
  transition: border-color 0.15s;
}

.qs-textarea:focus {
  outline: none;
  border-color: var(--accent);
}

.qs-input-footer {
  display: flex;
  align-items: center;
  gap: 1rem;
}

.qs-category {
  background: var(--bg);
  border: 1px solid var(--border);
  color: var(--text2);
  font-size: 0.875rem;
  padding: 0.5rem 0.75rem;
  border-radius: 6px;
  flex-shrink: 0;
}

.qs-scan-btn {
  flex: 1;
  background: var(--accent);
  color: #fff;
  border: none;
  border-radius: 8px;
  font-size: 1rem;
  font-weight: 600;
  padding: 0.75rem 1.5rem;
  cursor: pointer;
  transition: opacity 0.15s;
}

.qs-scan-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.qs-scan-btn:not(:disabled):hover {
  opacity: 0.88;
}

/* Running */
.qs-running {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.qs-progress-steps {
  display: flex;
  align-items: center;
  gap: 0;
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 1.25rem 1.75rem;
}

.qs-step {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  flex: 1;
}

.qs-step-line {
  width: 2rem;
  height: 1px;
  background: var(--border);
  flex-shrink: 0;
}

.step-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  border: 2px solid var(--border2);
  background: transparent;
  transition: all 0.2s;
  flex-shrink: 0;
}

.step-active .step-dot {
  border-color: var(--accent);
  background: var(--accent);
  box-shadow: 0 0 0 3px rgba(232, 93, 38, 0.25);
}

.step-done .step-dot {
  border-color: #4caf7d;
  background: #4caf7d;
}

.step-label {
  font-size: 0.8125rem;
  color: var(--text3);
}

.step-active .step-label {
  color: var(--accent);
  font-weight: 600;
}

.step-done .step-label {
  color: #4caf7d;
}

.qs-segments-row {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.qs-segments-label {
  font-size: 0.8125rem;
  color: var(--text3);
  flex-shrink: 0;
}

.qs-segments {
  display: flex;
  gap: 0.4rem;
  flex-wrap: wrap;
}

.seg-badge {
  font-size: 0.75rem;
  font-weight: 600;
  padding: 0.2rem 0.5rem;
  border-radius: 4px;
}

.seg-badge.role-champion { background: rgba(74, 144, 217, 0.15); color: #4a90d9; }
.seg-badge.role-swing { background: rgba(232, 93, 38, 0.12); color: var(--accent); }
.seg-badge.role-stress_test { background: rgba(200, 80, 80, 0.12); color: #c85050; }

/* Live feed */
.qs-live-feed {
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: 8px;
  overflow: hidden;
}

.feed-item {
  display: flex;
  align-items: baseline;
  gap: 0.75rem;
  padding: 0.625rem 1rem;
  border-bottom: 0.5px solid var(--border);
  font-size: 0.8125rem;
}

.feed-item:last-child {
  border-bottom: none;
}

.feed-seg {
  color: var(--text2);
  font-weight: 500;
  white-space: nowrap;
  flex-shrink: 0;
  min-width: 130px;
}

.feed-score {
  font-weight: 700;
  font-size: 0.75rem;
  flex-shrink: 0;
}

.score-positive { color: #4caf7d; }
.score-mixed { color: #e8a03a; }
.score-negative { color: #c85050; }

.feed-text {
  color: var(--text3);
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* Spinner */
.qs-spinner {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.75rem;
  padding: 0.5rem 0;
}

.spinner-ring {
  width: 20px;
  height: 20px;
  border: 2px solid var(--border);
  border-top-color: var(--accent);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.spinner-label {
  font-size: 0.875rem;
  color: var(--text3);
}

/* Results */
.qs-results {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.result-section {
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 1.25rem 1.5rem;
}

.result-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 1rem;
}

.result-section-title {
  font-size: 0.75rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--text3);
  margin-bottom: 1rem;
}

.supporter-title { color: #4caf7d; }
.resistor-title { color: #c85050; }

/* Bullets */
.bullets-list {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.bullet-item {
  display: flex;
  align-items: flex-start;
  gap: 0.75rem;
}

.bullet-num {
  width: 24px;
  height: 24px;
  background: rgba(232, 93, 38, 0.15);
  color: var(--accent);
  border-radius: 50%;
  font-size: 0.75rem;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-top: 1px;
}

.bullet-text {
  flex: 1;
  font-size: 0.9375rem;
  color: var(--text);
  line-height: 1.55;
}

.copy-btn {
  background: none;
  border: none;
  color: var(--text3);
  cursor: pointer;
  font-size: 0.875rem;
  padding: 0.2rem;
  opacity: 0;
  transition: opacity 0.15s;
  flex-shrink: 0;
}

.bullet-item:hover .copy-btn {
  opacity: 1;
}

/* Segment chips */
.seg-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.seg-chip {
  font-size: 0.8125rem;
  font-weight: 500;
  padding: 0.3rem 0.7rem;
  border-radius: 100px;
  border: 1px solid;
}

.seg-chip.supporter {
  background: rgba(76, 175, 125, 0.1);
  color: #4caf7d;
  border-color: rgba(76, 175, 125, 0.3);
}

.seg-chip.resistor {
  background: rgba(200, 80, 80, 0.1);
  color: #c85050;
  border-color: rgba(200, 80, 80, 0.3);
}

.no-data {
  font-size: 0.8125rem;
  color: var(--text3);
  font-style: italic;
}

/* FGQ */
.fgq-block {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.fgq-item {
  display: flex;
  gap: 0.75rem;
  align-items: flex-start;
}

.fgq-num {
  color: var(--text3);
  font-size: 0.875rem;
  font-weight: 600;
  flex-shrink: 0;
  min-width: 1.5rem;
}

.fgq-text {
  font-size: 0.9375rem;
  color: var(--text);
  line-height: 1.55;
}

.copy-all-btn {
  align-self: flex-start;
  background: none;
  border: 1px solid var(--border);
  color: var(--text3);
  font-size: 0.8125rem;
  padding: 0.35rem 0.75rem;
  border-radius: 6px;
  cursor: pointer;
  margin-top: 0.5rem;
  transition: border-color 0.15s, color 0.15s;
}

.copy-all-btn:hover {
  border-color: var(--accent);
  color: var(--accent);
}

/* Segments used */
.segments-used-section {
  background: transparent;
  border-color: var(--border);
}

.seg-used-list {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.seg-used-item {
  font-size: 0.8rem;
  padding: 0.2rem 0.6rem;
  border-radius: 4px;
}

.seg-used-item.role-champion { background: rgba(74, 144, 217, 0.1); color: #4a90d9; }
.seg-used-item.role-swing { background: rgba(232, 93, 38, 0.1); color: var(--accent); }
.seg-used-item.role-stress_test { background: rgba(200, 80, 80, 0.1); color: #c85050; }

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
  text-decoration: none;
  cursor: pointer;
  border: none;
  transition: opacity 0.15s;
  display: inline-flex;
  align-items: center;
}

.cta-btn.primary {
  background: var(--accent);
  color: #fff;
}

.cta-btn.secondary {
  background: var(--surface);
  border: 1px solid var(--border);
  color: var(--text2);
}

.cta-btn:hover {
  opacity: 0.85;
}

/* Error */
.qs-error {
  background: rgba(200, 80, 80, 0.1);
  border: 1px solid rgba(200, 80, 80, 0.3);
  border-radius: 8px;
  padding: 1.25rem;
  color: #c85050;
  display: flex;
  align-items: center;
  gap: 1rem;
}

@media (max-width: 640px) {
  .result-row {
    grid-template-columns: 1fr;
  }

  .qs-progress-steps {
    flex-direction: column;
    gap: 0.75rem;
    align-items: flex-start;
  }

  .qs-step-line {
    display: none;
  }
}
</style>
