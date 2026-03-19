<template>
  <div class="sim-layout">

    <!-- LEFT: Graph (fills full height) -->
    <div class="left-panel">
      <GraphVisualizer
        :projectId="projectId"
        :activeNodes="activeNodes"
        :pollingActive="status?.status === 'running'"
        @node-selected="selectedNode = $event"
      />
    </div>

    <!-- RIGHT: All simulation status content -->
    <div class="right-panel">

      <!-- Error state -->
      <div v-if="status?.status === 'failed'" class="status-failed">
        <div class="failed-icon">✕</div>
        <h2>Simulation Failed</h2>
        <p class="failed-message">{{ status.message || 'An unexpected error occurred.' }}</p>
        <router-link :to="{ name: 'project', params: { id: projectId } }" class="action-btn secondary">
          ← Back to Project
        </router-link>
      </div>

      <template v-else>

        <!-- Breadcrumb -->
        <nav class="breadcrumb">
          <router-link to="/">Home</router-link>
          <span class="bc-sep">/</span>
          <router-link :to="{ name: 'project', params: { id: projectId } }">Project</router-link>
          <span class="bc-sep">/</span>
          <span>Simulation</span>
        </nav>

        <div class="sim-header">
          <h1 class="sim-title">Running Simulation</h1>
          <span class="sim-id">{{ simulationId }}</span>
        </div>

        <!-- Progress card -->
        <div class="progress-card">
          <div class="progress-meta">
            <div class="meta-item">
              <span class="meta-label">Round</span>
              <span class="meta-value">{{ status?.round_current ?? 0 }} of {{ status?.round_total ?? '…' }}</span>
            </div>
            <div class="meta-item">
              <span class="meta-label">Agents</span>
              <span class="meta-value">
                {{ status?.agents_complete ?? 0 }} / {{ status?.agents_total ?? '…' }}
              </span>
            </div>
            <div class="meta-item">
              <span class="meta-label">Status</span>
              <span class="meta-value status-text" :class="statusClass">
                {{ statusLabel }}
              </span>
            </div>
          </div>

          <!-- Progress bar -->
          <div class="progress-bar-track">
            <div
              class="progress-bar-fill"
              :style="{ width: progressPct + '%' }"
              :class="{ complete: status?.status === 'complete' }"
            ></div>
          </div>
          <div class="progress-pct-label">{{ progressPct.toFixed(0) }}% complete</div>

          <!-- Status message -->
          <p v-if="status?.message" class="status-message">{{ status.message }}</p>
        </div>

        <!-- Community sentiment cards -->
        <section v-if="communityCards.length">
          <h2 class="section-heading">Community Response</h2>
          <div class="community-grid">
            <div
              v-for="card in communityCards"
              :key="card.name"
              class="community-card"
              :style="{ borderTopColor: card.color }"
            >
              <div class="card-community-name">{{ card.name }}</div>
              <p class="card-excerpt">{{ card.excerpt }}</p>
            </div>
          </div>
        </section>

        <!-- Complete banner -->
        <div v-if="status?.status === 'complete'" class="complete-banner">
          <div class="complete-icon">✓</div>
          <div class="complete-text">
            <h2>Simulation Complete</h2>
            <p>All {{ status.agents_total }} agents responded across {{ status.round_total }} rounds.</p>
          </div>
          <router-link
            :to="{ name: 'report', params: { projectId, simulationId } }"
            class="action-btn primary"
          >
            View Report →
          </router-link>
        </div>

      </template>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { streamSimulationStatus } from '../services/api.js'
import GraphVisualizer from '../components/GraphVisualizer.vue'

const props = defineProps({
  projectId: { type: String, required: true },
  simulationId: { type: String, required: true },
})

const status = ref(null)
const activeNodes = ref([])
const selectedNode = ref(null)

const COMMUNITY_COLORS = {
  'Leading Lifestyles': '#4a90d9',
  'Metrotechs': '#7b5ea7',
  'Aspirationals': '#e67e22',
  'Hearth and Home': '#27ae60',
  'Doing Fine': '#c0392b',
  'Fair Go': '#16a085',
}

const HELIX_COMMUNITIES = [
  'Leading Lifestyles',
  'Metrotechs',
  'Aspirationals',
  'Hearth and Home',
  'Doing Fine',
  'Fair Go',
]

const communityCards = ref(
  HELIX_COMMUNITIES.map((name) => ({
    name,
    color: COMMUNITY_COLORS[name] || '#4a90d9',
    excerpt: 'Awaiting first round results…',
  }))
)

const progressPct = computed(() => {
  if (!status.value) return 0
  const { round_current, round_total } = status.value
  if (!round_total) return 0
  if (status.value.status === 'complete') return 100
  return Math.min(100, (round_current / round_total) * 100)
})

const statusLabel = computed(() => {
  if (!status.value) return 'Initialising…'
  switch (status.value.status) {
    case 'running': return 'Running'
    case 'complete': return 'Complete'
    case 'failed': return 'Failed'
    default: return status.value.status
  }
})

const statusClass = computed(() => {
  if (!status.value) return ''
  return status.value.status
})

function handleStatus(s) {
  status.value = s

  if (s.active_nodes?.length) {
    activeNodes.value = s.active_nodes
  }

  if (s.community_sentiment) {
    communityCards.value = HELIX_COMMUNITIES.map((name) => ({
      name,
      color: COMMUNITY_COLORS[name] || '#4a90d9',
      excerpt: s.community_sentiment[name] || 'No response this round.',
    }))
  } else if (s.message && s.message !== 'Simulation initialising.') {
    const excerpt = s.message.slice(0, 160)
    communityCards.value = HELIX_COMMUNITIES.map((name) => ({
      name,
      color: COMMUNITY_COLORS[name] || '#4a90d9',
      excerpt,
    }))
  }
}

function handleDone(finalStatus) {
  if (finalStatus) {
    status.value = finalStatus
  }
}

let cleanup = null

onMounted(() => {
  cleanup = streamSimulationStatus(
    props.simulationId,
    props.projectId,
    handleStatus,
    handleDone,
  )
})

onUnmounted(() => {
  if (cleanup) cleanup()
})
</script>

<style scoped>
.sim-layout {
  display: grid;
  grid-template-columns: 1fr 420px;
  gap: 1rem;
  height: calc(100vh - 60px);
  min-height: 600px;
}

.left-panel {
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.right-panel {
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 1rem;
  padding-right: 0.25rem;
}

/* Breadcrumb */
.breadcrumb {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.825rem;
  color: var(--text3);
}

.breadcrumb a {
  color: var(--accent);
  text-decoration: none;
}

.breadcrumb a:hover {
  text-decoration: underline;
}

.bc-sep { color: var(--border2); }

/* Header */
.sim-header {
  display: flex;
  align-items: baseline;
  gap: 1rem;
  flex-wrap: wrap;
}

.sim-title {
  font-size: 1.4rem;
  font-weight: 800;
  color: var(--text);
}

.sim-id {
  font-size: 0.7rem;
  color: var(--text3);
  font-family: 'DM Mono', monospace;
}

/* Progress card */
.progress-card {
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 0.875rem;
}

.progress-meta {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 0.75rem;
}

.meta-item {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
}

.meta-label {
  font-size: 0.65rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--text3);
}

.meta-value {
  font-size: 1rem;
  font-weight: 700;
  color: var(--text);
}

.status-text.running { color: var(--accent); }
.status-text.complete { color: var(--green); }
.status-text.failed { color: var(--red); }

/* Progress bar */
.progress-bar-track {
  height: 8px;
  background: var(--bg3);
  border-radius: 4px;
  overflow: hidden;
}

.progress-bar-fill {
  height: 100%;
  background: var(--accent);
  border-radius: 4px;
  transition: width 1s ease;
}

.progress-bar-fill.complete {
  background: var(--green);
}

.progress-pct-label {
  font-size: 0.7rem;
  color: var(--text3);
  text-align: right;
}

.status-message {
  font-size: 0.825rem;
  color: var(--text2);
  padding: 0.4rem 0.625rem;
  background: var(--accent-bg);
  border-left: 3px solid var(--accent);
  border-radius: 0 4px 4px 0;
}

/* Section */
.section-heading {
  font-size: 0.7rem;
  font-weight: 700;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--text3);
  margin-bottom: 0.75rem;
}

/* Community grid */
.community-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.625rem;
}

.community-card {
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-top-width: 3px;
  border-radius: 8px;
  padding: 0.625rem;
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
}

.card-community-name {
  font-size: 0.65rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--text);
}

.card-excerpt {
  font-size: 0.775rem;
  color: var(--text2);
  line-height: 1.45;
}

/* Complete banner */
.complete-banner {
  display: flex;
  align-items: center;
  gap: 1rem;
  padding: 1rem 1.25rem;
  background: var(--green-bg);
  border: 0.5px solid var(--green-bd);
  border-radius: var(--radius-lg);
  flex-wrap: wrap;
}

.complete-icon {
  font-size: 1.25rem;
  color: var(--green);
  background: var(--green-bd);
  width: 36px;
  height: 36px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.complete-text {
  flex: 1;
}

.complete-text h2 {
  font-size: 0.9375rem;
  font-weight: 700;
  color: var(--green);
}

.complete-text p {
  font-size: 0.8125rem;
  color: var(--green);
  opacity: 0.8;
}

/* Failed state */
.status-failed {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 1rem;
  padding: 2rem 1.5rem;
  background: var(--red-bg);
  border: 0.5px solid #e8b4b4;
  border-radius: var(--radius-lg);
}

.failed-icon {
  font-size: 1.5rem;
  color: var(--red);
  background: #f5d0d0;
  width: 44px;
  height: 44px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
}

.status-failed h2 {
  font-size: 1.1rem;
  color: var(--red);
}

.failed-message {
  font-size: 0.875rem;
  color: var(--red);
  opacity: 0.8;
  max-width: 360px;
}

/* Buttons */
.action-btn {
  padding: 0.55rem 1.2rem;
  border: none;
  border-radius: var(--radius);
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
  text-decoration: none;
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  transition: background 0.15s, transform 0.1s;
  font-family: inherit;
}

.action-btn.primary {
  background: var(--accent);
  color: #ffffff;
}

.action-btn.primary:hover {
  background: var(--accent2);
  transform: translateY(-1px);
}

.action-btn.secondary {
  background: var(--surface);
  color: var(--text);
  border: 0.5px solid var(--border2);
}

.action-btn.secondary:hover {
  background: var(--bg2);
}

@media (max-width: 900px) {
  .sim-layout {
    grid-template-columns: 1fr;
    height: auto;
  }

  .left-panel {
    height: 400px;
  }

  .community-grid {
    grid-template-columns: 1fr 1fr;
  }
}

@media (max-width: 480px) {
  .community-grid {
    grid-template-columns: 1fr;
  }
}
</style>
