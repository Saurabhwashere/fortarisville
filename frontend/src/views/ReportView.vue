<template>
  <div class="report-view">
    <!-- Breadcrumb -->
    <nav class="breadcrumb">
      <router-link to="/">Home</router-link>
      <span class="bc-sep">/</span>
      <router-link :to="{ name: 'project', params: { id: projectId } }">Project</router-link>
      <span class="bc-sep">/</span>
      <router-link :to="{ name: 'simulation', params: { projectId, simulationId } }">Simulation</router-link>
      <span class="bc-sep">/</span>
      <span>Report</span>
    </nav>

    <!-- Page header -->
    <div class="report-header">
      <div class="report-title-block">
        <h1 class="report-title">Decision Readout</h1>
        <span class="report-sim-id">{{ simulationId }}</span>
      </div>
      <div class="header-actions">
        <button
          class="action-btn secondary"
          @click="downloadReport"
          :disabled="!reportText || loading"
        >
          Download .txt
        </button>
      </div>
    </div>

    <!-- Loading state (before any text arrives) -->
    <div v-if="loading && !reportText" class="loading-panel">
      <div class="spinner"></div>
      <div class="loading-text">
        <p>Generating report…</p>
        <p class="loading-sub">The LLM is writing a structured research report based on simulation results.</p>
      </div>
    </div>

    <!-- Error -->
    <div v-if="error" class="error-block">
      <strong>Report generation failed:</strong> {{ error }}
    </div>

    <!-- Two-column layout once we have content -->
    <div v-if="reportText || loading" class="report-layout">
      <!-- Left: report text -->
      <div class="report-main">
        <!-- Streaming indicator while loading -->
        <div v-if="loading" class="streaming-badge">
          <span class="stream-dot"></span>
          Streaming…
        </div>

        <!-- Report body -->
        <div class="report-body" ref="reportBodyEl">
          <div
            v-for="(block, i) in renderedBlocks"
            :key="i"
            :class="block.type"
            v-html="block.html"
          ></div>
          <!-- Blinking cursor while streaming -->
          <span v-if="loading" class="cursor">▌</span>
        </div>
      </div>

      <!-- Right sidebar: community breakdown -->
      <aside class="report-sidebar" v-if="communityRows.length">
        <h3 class="sidebar-heading">Community Distribution</h3>
        <div class="sidebar-bars">
          <div
            v-for="row in communityRows"
            :key="row.name"
            class="sidebar-bar-row"
          >
            <span class="sidebar-community-name">{{ row.name }}</span>
            <div class="bar-track">
              <div
                class="bar-fill"
                :style="{ width: row.pct + '%', background: row.color }"
              ></div>
            </div>
            <span class="sidebar-pct">{{ row.pct.toFixed(1) }}%</span>
          </div>
        </div>
      </aside>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { streamReport, getSimulationReportMeta } from '../services/api.js'

const props = defineProps({
  projectId: { type: String, required: true },
  simulationId: { type: String, required: true },
})

const reportText = ref('')
const loading = ref(true)
const error = ref('')
const communityData = ref({})
const reportBodyEl = ref(null)

let abortController = null

const COMMUNITY_COLORS = {
  'Individual Contributor': '#4a90d9',
  'Senior Lead IC': '#7b5ea7',
  'Manager': '#e67e22',
  'Senior Manager Director': '#27ae60',
  'Executive': '#c0392b',
}

const HELIX_COMMUNITIES = [
  'Individual Contributor',
  'Senior Lead IC',
  'Manager',
  'Senior Manager Director',
  'Executive',
]

// ---------------------------------------------------------------------------
// Community sidebar
// ---------------------------------------------------------------------------

const communityRows = computed(() => {
  return Object.entries(communityData.value)
    .map(([name, data]) => ({
      name,
      pct: data.population_pct ?? data.pct ?? 0,
      count: data.count ?? 0,
      color: COMMUNITY_COLORS[name] || '#4a90d9',
    }))
    .sort((a, b) => b.pct - a.pct)
})

// ---------------------------------------------------------------------------
// Markdown-like renderer
// ## Heading → bold section heading
// ### Heading → smaller sub-heading
// Lines → paragraphs
// ---------------------------------------------------------------------------

const renderedBlocks = computed(() => {
  if (!reportText.value) return []

  const lines = reportText.value.split('\n')
  const blocks = []
  let paragraphLines = []

  const flushParagraph = () => {
    if (paragraphLines.length) {
      const text = paragraphLines.join(' ').trim()
      if (text) {
        blocks.push({ type: 'report-paragraph', html: escapeHtml(text) })
      }
      paragraphLines = []
    }
  }

  for (const line of lines) {
    if (line.startsWith('## ')) {
      flushParagraph()
      blocks.push({ type: 'report-h2', html: escapeHtml(line.slice(3)) })
    } else if (line.startsWith('### ')) {
      flushParagraph()
      blocks.push({ type: 'report-h3', html: escapeHtml(line.slice(4)) })
    } else if (line.startsWith('- ') || line.startsWith('* ')) {
      flushParagraph()
      blocks.push({ type: 'report-bullet', html: escapeHtml(line.slice(2)) })
    } else if (line.trim() === '') {
      flushParagraph()
    } else {
      paragraphLines.push(line)
    }
  }

  flushParagraph()
  return blocks
})

function escapeHtml(str) {
  return str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.*?)\*/g, '<em>$1</em>')
}

// ---------------------------------------------------------------------------
// Auto-scroll while streaming
// ---------------------------------------------------------------------------

function scrollToBottom() {
  if (reportBodyEl.value) {
    reportBodyEl.value.scrollTop = reportBodyEl.value.scrollHeight
  }
}

// ---------------------------------------------------------------------------
// Download
// ---------------------------------------------------------------------------

function downloadReport() {
  const text = reportText.value
  if (!text) return
  const blob = new Blob([text], { type: 'text/plain;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  const date = new Date().toISOString().slice(0, 10)
  a.download = `kaya-decision-test-${date}.txt`
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
}

// ---------------------------------------------------------------------------
// Lifecycle
// ---------------------------------------------------------------------------

onMounted(async () => {
  // Load community breakdown from report metadata (if available)
  try {
    const meta = await getSimulationReportMeta(props.simulationId, props.projectId)
    if (meta?.community_breakdown) {
      communityData.value = meta.community_breakdown
    }
  } catch (_) {
    // Not critical — sidebar will be empty
  }

  // Start streaming the report
  abortController = streamReport(
    props.simulationId,
    props.projectId,
    (chunk) => {
      reportText.value += chunk
      // Auto-scroll to bottom
      setTimeout(scrollToBottom, 0)
    },
    (err) => {
      loading.value = false
      if (err) {
        error.value = err.message || 'Report generation failed.'
      }
    },
  )
})

onUnmounted(() => {
  if (abortController) abortController.abort()
})
</script>

<style scoped>
.report-view {
  max-width: 1100px;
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

.breadcrumb a:hover { text-decoration: underline; }
.bc-sep { color: var(--border2); }

/* Header */
.report-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
  margin-bottom: 1.75rem;
  flex-wrap: wrap;
}

.report-title-block {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.report-title {
  font-size: 1.75rem;
  font-weight: 800;
  color: var(--text);
}

.report-sim-id {
  font-size: 0.75rem;
  color: var(--text3);
  font-family: 'DM Mono', monospace;
}

.header-actions {
  display: flex;
  gap: 0.75rem;
}

/* Layout */
.report-layout {
  display: grid;
  grid-template-columns: 1fr 260px;
  gap: 2rem;
  align-items: start;
}

/* Report main */
.report-main {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.streaming-badge {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.75rem;
  color: var(--accent);
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
}

.stream-dot {
  width: 8px;
  height: 8px;
  background: var(--accent);
  border-radius: 50%;
  animation: pulse 1s ease-in-out infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.4; transform: scale(0.75); }
}

/* Report body */
.report-body {
  font-family: 'DM Mono', monospace;
  font-size: 0.875rem;
  line-height: 1.75;
  color: var(--text2);
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 1.75rem 2rem;
  max-height: 72vh;
  overflow-y: auto;
}

/* Rendered block types */
:deep(.report-h2) {
  font-size: 1.05rem;
  font-weight: 700;
  color: var(--text);
  font-family: 'DM Sans', system-ui, sans-serif;
  margin-top: 1.5rem;
  margin-bottom: 0.5rem;
  padding-bottom: 0.3rem;
  border-bottom: 2px solid var(--accent);
  letter-spacing: -0.01em;
}

:deep(.report-h3) {
  font-size: 0.9rem;
  font-weight: 700;
  color: var(--text);
  font-family: 'DM Sans', system-ui, sans-serif;
  margin-top: 1rem;
  margin-bottom: 0.25rem;
}

:deep(.report-paragraph) {
  margin-bottom: 0.75rem;
}

:deep(.report-bullet) {
  padding-left: 1.25rem;
  position: relative;
  margin-bottom: 0.3rem;
}

:deep(.report-bullet::before) {
  content: '–';
  position: absolute;
  left: 0;
  color: var(--accent);
}

/* Blinking cursor */
.cursor {
  color: var(--accent);
  animation: blink 0.9s step-end infinite;
}

@keyframes blink {
  0%, 100% { opacity: 1; }
  50% { opacity: 0; }
}

/* Sidebar */
.report-sidebar {
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 1.25rem;
  position: sticky;
  top: 72px;
}

.sidebar-heading {
  font-size: 0.7rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.1em;
  color: var(--text3);
  margin-bottom: 1rem;
}

.sidebar-bars {
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
}

.sidebar-bar-row {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
}

.sidebar-community-name {
  font-size: 0.75rem;
  color: var(--text);
  font-weight: 500;
}

.bar-track {
  height: 8px;
  background: var(--bg3);
  border-radius: 4px;
  overflow: hidden;
}

.bar-fill {
  height: 100%;
  border-radius: 4px;
  transition: width 0.8s ease;
}

.sidebar-pct {
  font-size: 0.7rem;
  color: var(--text3);
  font-variant-numeric: tabular-nums;
  text-align: right;
}

/* Loading panel */
.loading-panel {
  display: flex;
  align-items: center;
  gap: 1.25rem;
  padding: 2rem;
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: var(--radius-lg);
  margin-bottom: 1rem;
}

.loading-text p {
  color: var(--text);
  font-size: 0.9375rem;
  font-weight: 600;
}

.loading-sub {
  font-size: 0.825rem !important;
  font-weight: 400 !important;
  color: var(--text3) !important;
  margin-top: 0.25rem;
}

/* Error */
.error-block {
  background: var(--red-bg);
  border: 0.5px solid #e8b4b4;
  border-radius: var(--radius);
  padding: 0.875rem 1rem;
  color: var(--red);
  font-size: 0.9rem;
  margin-bottom: 1rem;
}

/* Buttons */
.action-btn {
  padding: 0.55rem 1.1rem;
  border-radius: var(--radius);
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
  text-decoration: none;
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  transition: background 0.15s, transform 0.1s;
  border: none;
  font-family: inherit;
}

.action-btn.secondary {
  background: var(--surface);
  color: var(--text);
  border: 0.5px solid var(--border2);
}

.action-btn.secondary:hover:not(:disabled) {
  background: var(--bg2);
  transform: translateY(-1px);
}

.action-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

/* Spinner */
.spinner {
  width: 32px;
  height: 32px;
  border: 3px solid var(--border);
  border-top-color: var(--accent);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
  flex-shrink: 0;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

@media (max-width: 860px) {
  .report-layout {
    grid-template-columns: 1fr;
  }

  .report-sidebar {
    position: static;
  }
}
</style>
