<template>
  <div class="project-view">
    <!-- Loading state -->
    <div v-if="loading" class="state-panel">
      <div class="spinner"></div>
      <p>Loading project…</p>
    </div>

    <!-- Error state -->
    <div v-else-if="error" class="error-block">
      <strong>Failed to load project:</strong> {{ error }}
      <router-link to="/" class="back-link">← Return to home</router-link>
    </div>

    <!-- Project loaded -->
    <template v-else-if="project">
      <!-- Breadcrumb -->
      <nav class="breadcrumb">
        <router-link to="/">Home</router-link>
        <span class="bc-sep">/</span>
        <span>{{ project.name }}</span>
      </nav>

      <!-- Header -->
      <div class="project-header">
        <div class="project-meta">
          <h1 class="project-name">{{ project.name }}</h1>
          <span class="project-date">Created {{ formatDate(project.created_at) }}</span>
        </div>
        <span class="status-badge" :class="project.status">{{ project.status }}</span>
      </div>

      <!-- Scenario summary -->
      <section class="section" v-if="graph">
        <h2 class="section-heading">Scenario Summary</h2>
        <p class="scenario-text">{{ graph.scenario_summary }}</p>
      </section>

      <!-- Simulation axes -->
      <section class="section" v-if="graph && graph.simulation_axes?.length">
        <h2 class="section-heading">Simulation Axes</h2>
        <ul class="axes-list">
          <li v-for="axis in graph.simulation_axes" :key="axis" class="axis-item">
            {{ axis }}
          </li>
        </ul>
      </section>

      <!-- Helix community breakdown -->
      <section class="section" v-if="communityRows.length">
        <h2 class="section-heading">Helix Community Population Distribution</h2>
        <div class="community-bars">
          <div
            v-for="row in communityRows"
            :key="row.name"
            class="community-row"
          >
            <span class="community-name">{{ row.name }}</span>
            <div class="bar-track">
              <div
                class="bar-fill"
                :style="{ width: row.pct + '%', background: row.color }"
              ></div>
            </div>
            <span class="community-pct">{{ row.pct.toFixed(1) }}%</span>
          </div>
        </div>
      </section>

      <!-- Run simulation -->
      <section class="section section-actions">
        <div v-if="simError" class="error-block">
          <strong>Error:</strong> {{ simError }}
        </div>
        <button
          class="action-btn primary"
          @click="handleRunSimulation"
          :disabled="simLoading"
        >
          <span v-if="simLoading" class="btn-loading">
            <span class="spinner-sm"></span>
            Starting simulation…
          </span>
          <span v-else>Run Simulation</span>
        </button>
        <p class="sim-hint">
          Will run with {{ populationSize }} agents over {{ rounds }} rounds
          using the knowledge graph built from this project's scenario.
        </p>
      </section>
    </template>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { getProject, runSimulation } from '../services/api.js'

const props = defineProps({
  id: { type: String, required: true },
})

const router = useRouter()

const project = ref(null)
const loading = ref(true)
const error = ref('')
const simLoading = ref(false)
const simError = ref('')

const populationSize = computed(() => project.value?.population_size ?? 500)
const rounds = computed(() => project.value?.rounds ?? 10)

const COMMUNITY_COLORS = {
  'Leading Lifestyles': '#4a90d9',
  'Metrotechs': '#7b5ea7',
  'Aspirationals': '#e67e22',
  'Hearth and Home': '#27ae60',
  'Doing Fine': '#c0392b',
  'Fair Go': '#16a085',
}

const graph = computed(() => project.value?.graph || null)

const communityRows = computed(() => {
  if (!project.value?.graph?.community_breakdown) return []
  const breakdown = project.value.graph.community_breakdown

  // community_breakdown is a dict: { communityName: { count, population_pct } }
  return Object.entries(breakdown).map(([name, data]) => ({
    name,
    pct: data.population_pct ?? data.pct ?? 0,
    count: data.count ?? 0,
    color: COMMUNITY_COLORS[name] || '#4a90d9',
  })).sort((a, b) => b.pct - a.pct)
})

function formatDate(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  return d.toLocaleDateString('en-AU', { year: 'numeric', month: 'short', day: 'numeric' })
}

async function fetchProject() {
  loading.value = true
  error.value = ''
  try {
    project.value = await getProject(props.id)
    // Seed population size from graph if available
    if (project.value?.graph?.simulation_axes) {
      // keep defaults
    }
  } catch (e) {
    error.value = e.message || 'Unknown error'
  } finally {
    loading.value = false
  }
}

async function handleRunSimulation() {
  simLoading.value = true
  simError.value = ''
  try {
    const seedText = project.value?.graph?.scenario_summary || ''
    const sim = await runSimulation(
      props.id,
      populationSize.value,
      rounds.value,
      seedText,
    )
    router.push({
      name: 'simulation',
      params: { projectId: props.id, simulationId: sim.id },
    })
  } catch (e) {
    simError.value = e.message || 'Failed to start simulation.'
  } finally {
    simLoading.value = false
  }
}

onMounted(fetchProject)
</script>

<style scoped>
.project-view {
  max-width: 820px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 0;
}

/* Breadcrumb */
.breadcrumb {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.825rem;
  color: var(--text3);
  margin-bottom: 1.5rem;
}

.breadcrumb a {
  color: var(--accent);
  text-decoration: none;
}

.breadcrumb a:hover {
  text-decoration: underline;
}

.bc-sep {
  color: var(--border2);
}

/* Header */
.project-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
  margin-bottom: 2rem;
  flex-wrap: wrap;
}

.project-meta {
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
}

.project-name {
  font-size: 1.75rem;
  font-weight: 800;
  color: var(--text);
  line-height: 1.2;
}

.project-date {
  font-size: 0.8rem;
  color: var(--text3);
}

.status-badge {
  padding: 0.25rem 0.75rem;
  border-radius: 20px;
  font-size: 0.75rem;
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  background: var(--bg2);
  color: var(--text2);
  white-space: nowrap;
}

.status-badge.graph_ready {
  background: var(--green-bg);
  color: var(--green);
}

.status-badge.pending {
  background: var(--amber-bg);
  color: var(--amber);
}

/* Sections */
.section {
  padding: 1.5rem 0;
  border-bottom: 1px solid var(--border);
}

.section:last-child {
  border-bottom: none;
}

.section-heading {
  font-size: 0.75rem;
  font-weight: 700;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--text3);
  margin-bottom: 1rem;
}

.scenario-text {
  color: var(--text2);
  line-height: 1.75;
  font-size: 0.9375rem;
}

/* Axes */
.axes-list {
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.axis-item {
  padding: 0.5rem 0.875rem;
  background: var(--accent-bg);
  border-left: 3px solid var(--accent);
  border-radius: 0 4px 4px 0;
  font-size: 0.9rem;
  color: var(--text);
}

/* Community bars */
.community-bars {
  display: flex;
  flex-direction: column;
  gap: 0.625rem;
}

.community-row {
  display: grid;
  grid-template-columns: 160px 1fr 50px;
  align-items: center;
  gap: 0.75rem;
}

.community-name {
  font-size: 0.825rem;
  color: var(--text2);
  font-weight: 500;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.bar-track {
  height: 20px;
  background: var(--bg3);
  border-radius: 3px;
  overflow: hidden;
}

.bar-fill {
  height: 100%;
  border-radius: 3px;
  transition: width 0.8s ease;
}

.community-pct {
  font-size: 0.8rem;
  color: var(--text2);
  text-align: right;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

/* Actions */
.section-actions {
  display: flex;
  flex-direction: column;
  gap: 0.875rem;
  align-items: flex-start;
}

.sim-hint {
  font-size: 0.825rem;
  color: var(--text3);
}

.action-btn {
  padding: 0.75rem 1.75rem;
  border: none;
  border-radius: 10px;
  font-size: 0.9375rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s, transform 0.1s;
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  font-family: inherit;
}

.action-btn.primary {
  background: var(--accent);
  color: #ffffff;
}

.action-btn.primary:hover:not(:disabled) {
  background: var(--accent2);
  transform: translateY(-1px);
}

.action-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
  transform: none;
}

/* State panels */
.state-panel {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 1rem;
  min-height: 200px;
  color: var(--text3);
}

.error-block {
  background: var(--red-bg);
  border: 0.5px solid #e8b4b4;
  border-radius: 10px;
  padding: 0.875rem 1rem;
  color: var(--red);
  font-size: 0.9rem;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.back-link {
  color: var(--accent);
  text-decoration: none;
  font-size: 0.875rem;
}

/* Spinners */
.spinner {
  width: 32px;
  height: 32px;
  border: 3px solid var(--border);
  border-top-color: var(--accent);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

.spinner-sm {
  width: 14px;
  height: 14px;
  border: 2px solid rgba(255, 255, 255, 0.4);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 0.7s linear infinite;
  flex-shrink: 0;
}

.btn-loading {
  display: inline-flex;
  align-items: center;
  gap: 0.6rem;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

@media (max-width: 600px) {
  .community-row {
    grid-template-columns: 120px 1fr 44px;
  }
}
</style>
