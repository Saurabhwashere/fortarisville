<template>
  <div class="screen">
    <!-- Progress bar -->
    <div class="prog-wrap">
      <div class="prog-fill" :style="{ width: overallProgress + '%' }" />
    </div>

    <!-- Status bar -->
    <div class="sim-status-bar">
      <span class="sim-status-text">{{ statusText }}</span>
      <span v-if="!isDone" style="font-size:0.8125rem; color:var(--text3);">{{ respondentsComplete }} / {{ totalRespondents }} responses</span>
    </div>

    <!-- Live aggregate score (once ≥1 complete) -->
    <div v-if="liveAggregate !== null" class="live-score-wrap">
      <div class="live-score-label">Live aggregate intent</div>
      <div class="live-score-val">{{ Math.round(liveAggregate) }}%</div>
    </div>

    <!-- Segment rows -->
    <div class="sim-rows-card">
      <div v-for="(state, segId) in segmentStates" :key="segId" class="sim-row">
        <div class="sim-name">
          <span class="sdot" :class="'sdot-' + state.status"></span>
          <span class="sim-name-text">{{ state.name }}</span>
        </div>
        <div class="sim-bar-bg">
          <div
            class="sim-bar-fill"
            :style="{
              width: state.status === 'done' ? '100%' : (state.received / respondentsPerSegment * 100) + '%',
              background: roleColor(state.role),
            }"
          />
        </div>
        <div class="sim-pct" :style="{ color: state.status === 'done' ? scoreColor(state.score) : 'var(--text3)' }">
          {{ state.status === 'done' ? Math.round(state.score) + '%' : state.received + '/' + respondentsPerSegment }}
        </div>
        <div class="sim-resp">
          <span class="sc-role" :class="roleClass(state.role)">{{ roleLabel(state.role) }}</span>
        </div>
      </div>
    </div>

    <!-- Live responses panel -->
    <div class="live-panel">
      <div class="live-header">
        <span>Live responses</span>
        <span>{{ liveResponses.length }} shown</span>
      </div>
      <div class="live-body">
        <div v-if="!liveResponses.length && !isDone" class="typing">
          <span></span><span></span><span></span>
        </div>
        <div v-for="(r, i) in liveResponses" :key="i">
          <div class="li-seg">{{ r.segName }}</div>
          <div class="li-quote">{{ r.text }}</div>
          <div class="li-score">{{ r.label }} · {{ r.score }}%</div>
        </div>
      </div>
    </div>

    <!-- Done banner -->
    <div v-if="isDone" class="done-banner">
      <div>
        <div class="done-text">Simulation complete</div>
        <div class="done-sub">{{ Object.keys(segmentStates).length }} segments processed</div>
      </div>
      <button class="btn btn-accent" @click="emit('done', reportData)">View results →</button>
    </div>

    <!-- Stop button -->
    <div v-if="!isDone" style="display:flex; justify-content:flex-end; margin-top:0.5rem;">
      <button class="btn btn-secondary" @click="stopSimulation">Stop</button>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onUnmounted } from 'vue'
import { DISPLAY_NAMES } from '../../data/segmentDisplayNames.js'
import { streamDirectSimulate } from '../../services/api.js'

const props = defineProps({
  stimulusData:          { type: Object, required: true },
  selectedIds:           { type: Object, required: true }, // Set
  segmentRoles:          { type: Object, required: true },
  respondentsPerSegment: { type: Number, required: true },
})

const emit = defineEmits(['done', 'stop'])

// State
const segmentStates = reactive({})
const liveResponses = ref([])
const overallProgress = ref(0)
const statusText = ref('Starting simulation…')
const isDone = ref(false)
const reportData = ref(null)
let simController = null

const ids = [...props.selectedIds]

// Initialise segment states
for (const id of ids) {
  segmentStates[id] = {
    name: DISPLAY_NAMES[id]?.name || id,
    role: props.segmentRoles[id] || 'swing',
    status: 'pending',
    received: 0,
    score: null,
  }
}

const totalRespondents = computed(() => ids.length * props.respondentsPerSegment)

const respondentsComplete = computed(() =>
  Object.values(segmentStates).reduce((s, st) => s + st.received, 0)
)

const liveAggregate = computed(() => {
  const done = Object.values(segmentStates).filter(s => s.status === 'done' && s.score !== null)
  if (!done.length) return null
  return done.reduce((sum, s) => sum + s.score, 0) / done.length
})

function roleColor(role) {
  if (role === 'champion')    return 'var(--green)'
  if (role === 'swing')       return 'var(--amber)'
  if (role === 'stress_test') return 'var(--red)'
  return 'var(--accent)'
}

function roleClass(role) {
  if (role === 'champion')    return 'role-c'
  if (role === 'swing')       return 'role-s'
  if (role === 'stress_test') return 'role-t'
  return ''
}

function roleLabel(role) {
  return { champion: 'Champion', swing: 'Swing', stress_test: 'Stress test' }[role] || role
}

function scoreColor(score) {
  if (score === null) return 'var(--text3)'
  if (score >= 65) return 'var(--green)'
  if (score >= 40) return 'var(--amber)'
  return 'var(--red)'
}

function handleSimEvent(data) {
  if (data.event === 'segment_start') {
    if (segmentStates[data.segment_id]) {
      segmentStates[data.segment_id].status = 'running'
    }
    statusText.value = `Simulating: ${data.segment_name}`
  }

  if (data.event === 'response') {
    const state = segmentStates[data.segment_id]
    if (state) {
      state.received = data.respondent_index
      state.score = data.score
    }
    const done = Object.values(segmentStates).reduce((s, st) => s + st.received, 0)
    overallProgress.value = Math.round((done / totalRespondents.value) * 100)
    liveResponses.value = [
      { segName: data.segment_name, text: data.response_text, label: data.score_label, score: data.score },
      ...liveResponses.value,
    ].slice(0, 8)
  }

  if (data.event === 'segment_complete') {
    const state = segmentStates[data.segment_id]
    if (state) {
      state.status = 'done'
      state.score = data.final_score
      state.received = props.respondentsPerSegment
    }
  }

  if (data.event === 'simulation_complete') {
    overallProgress.value = 100
    statusText.value = 'Simulation complete'
    reportData.value = data.report
    isDone.value = true
  }
}

function handleSimDone(err) {
  if (err) {
    statusText.value = `Error: ${err.message}`
  }
}

function stopSimulation() {
  if (simController) simController.abort()
  emit('stop')
}

onMounted(() => {
  statusText.value = `Simulating ${ids.length} segments × ${props.respondentsPerSegment} respondents…`
  simController = streamDirectSimulate(
    {
      stimulus: props.stimulusData.stimulus,
      category: props.stimulusData.category,
      questions: (props.stimulusData.questions || []).map(q => typeof q === 'string' ? q : q.text),
      segment_ids: ids,
      respondents_per_segment: props.respondentsPerSegment,
      segment_roles: { ...props.segmentRoles },
    },
    handleSimEvent,
    handleSimDone,
  )
})

onUnmounted(() => {
  if (simController && !isDone.value) {
    simController.abort()
  }
})
</script>

<style scoped>
.screen {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  animation: fadeUp 0.2s ease;
}

@keyframes fadeUp {
  from { opacity: 0; transform: translateY(5px); }
  to   { opacity: 1; transform: none; }
}

/* Progress bar */
.prog-wrap {
  height: 3px;
  background: var(--bg3);
  border-radius: 2px;
  overflow: hidden;
}

.prog-fill {
  height: 100%;
  background: var(--accent);
  border-radius: 2px;
  transition: width 0.4s ease;
}

/* Status bar */
.sim-status-bar {
  background: var(--bg2);
  border: 0.5px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 1rem 1.5rem;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.sim-status-text {
  font-size: 0.9375rem;
  color: var(--text2);
}

/* Live aggregate */
.live-score-wrap {
  text-align: center;
  padding: 0.75rem 0 0.25rem;
}

.live-score-label {
  font-size: 0.6875rem;
  font-weight: 500;
  color: var(--text3);
  letter-spacing: 0.05em;
  text-transform: uppercase;
  margin-bottom: 4px;
}

.live-score-val {
  font-family: 'Instrument Serif', serif;
  font-style: italic;
  font-size: 3.25rem;
  color: var(--accent);
  line-height: 1;
}

/* Segment rows */
.sim-rows-card {
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 0.5rem 1.5rem;
}

.sim-row {
  display: grid;
  grid-template-columns: 200px 1fr 60px 90px;
  align-items: center;
  gap: 14px;
  padding: 0.75rem 0;
  border-bottom: 0.5px solid var(--border);
}

.sim-row:last-child {
  border-bottom: none;
}

.sim-name {
  font-size: 0.9375rem;
  font-weight: 500;
  color: var(--text);
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  overflow: hidden;
}

.sim-name-text {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  min-width: 0;
}

/* Status dot */
.sdot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.sdot-pending { background: var(--border2); }
.sdot-running { background: var(--accent); animation: sdot-pulse 0.8s ease-in-out infinite; }
.sdot-done    { background: var(--green); }

@keyframes sdot-pulse {
  0%, 100% { opacity: 1; }
  50%       { opacity: 0.2; }
}

.sim-bar-bg {
  height: 6px;
  background: var(--bg3);
  border-radius: 3px;
  overflow: hidden;
}

.sim-bar-fill {
  height: 100%;
  border-radius: 3px;
  transition: width 0.5s ease;
}

.sim-pct {
  font-family: 'DM Mono', monospace;
  font-size: 0.875rem;
  text-align: right;
}

.sim-resp {
  font-size: 0.8125rem;
  color: var(--text3);
  text-align: right;
}

.sc-role {
  font-size: 0.6875rem;
  font-weight: 500;
  padding: 2px 8px;
  border-radius: 8px;
  display: inline-block;
}

.role-c { background: var(--green-bg); color: var(--green); }
.role-s { background: var(--amber-bg); color: var(--amber); }
.role-t { background: var(--red-bg); color: var(--red); }

/* Live panel */
.live-panel {
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: var(--radius-lg);
  overflow: hidden;
}

.live-header {
  padding: 0.875rem 1.5rem;
  border-bottom: 0.5px solid var(--border);
  font-size: 0.8125rem;
  font-weight: 500;
  color: var(--text2);
  letter-spacing: 0.03em;
  display: flex;
  justify-content: space-between;
  background: var(--bg2);
}

.live-body {
  padding: 1rem 1.5rem;
  max-height: 220px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  background: #1a1916;
}

.li-seg {
  font-size: 0.75rem;
  font-weight: 500;
  color: var(--text3);
  margin-bottom: 3px;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}

.li-quote {
  font-size: 0.9375rem;
  font-style: italic;
  color: #c8cac0;
  border-left: 2px solid #3a3830;
  padding-left: 0.875rem;
  line-height: 1.6;
}

.li-score {
  font-size: 0.75rem;
  color: #6b6860;
  margin-top: 4px;
  padding-left: 0.875rem;
  font-family: 'DM Mono', monospace;
}

/* Typing indicator */
.typing {
  display: flex;
  gap: 5px;
  align-items: center;
  padding: 0.375rem 0;
}

.typing span {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #3a3830;
  animation: tdot 0.9s infinite;
}

.typing span:nth-child(2) { animation-delay: 0.15s; }
.typing span:nth-child(3) { animation-delay: 0.3s; }

@keyframes tdot {
  0%, 80%, 100% { opacity: 0.3; transform: scale(1); }
  40%           { opacity: 1; transform: scale(1.3); }
}

/* Done banner */
.done-banner {
  background: var(--green-bg);
  border: 0.5px solid var(--green-bd);
  border-radius: var(--radius-lg);
  padding: 1rem 1.5rem;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.done-text {
  font-size: 0.9375rem;
  font-weight: 500;
  color: var(--green);
}

.done-sub {
  font-size: 0.8125rem;
  color: var(--green);
  opacity: 0.75;
  margin-top: 3px;
}

/* Buttons */
.btn {
  padding: 11px 24px;
  border-radius: var(--radius);
  font-size: 0.9375rem;
  font-family: inherit;
  cursor: pointer;
  font-weight: 500;
  transition: all 0.15s;
  border: none;
}

.btn-accent {
  background: var(--accent);
  color: #fff;
}

.btn-accent:hover {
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

@media (max-width: 640px) {
  .sim-row {
    grid-template-columns: 1fr 1fr 50px;
  }

  .sim-resp {
    display: none;
  }
}
</style>
