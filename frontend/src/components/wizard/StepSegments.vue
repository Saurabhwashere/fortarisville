<template>
  <div class="screen">
    <div class="screen-header">
      <h1 class="page-title">Select segments</h1>
      <p class="page-sub">Choose which employee segments to include in your simulation.</p>
    </div>

    <!-- AI Recommendation panel -->
    <div class="ai-panel">
      <!-- Initial state: help me choose button -->
      <div v-if="aiState === 'idle'" class="ai-banner orange">
        <div style="display:flex; justify-content:space-between; align-items:center; gap:12px;">
          <span>Let AI pick the most relevant segments for your stimulus.</span>
          <button class="btn btn-accent btn-sm" @click="requestAI">Help me choose</button>
        </div>
      </div>

      <!-- Loading -->
      <div v-else-if="aiState === 'loading'" class="ai-banner orange">
        <div style="display:flex; align-items:center; gap:10px;">
          <div class="ai-spinner"></div>
          <span>Analysing your stimulus…</span>
        </div>
      </div>

      <!-- Clarifying question -->
      <div v-else-if="aiState === 'question'" class="ai-question">
        <div class="ai-q-label">AI needs a bit more context</div>
        <div style="margin-bottom:12px; font-size:0.9375rem; color:var(--text);">{{ suggestResult.question }}</div>
        <div class="ai-answer-row">
          <input
            v-model="clarification"
            class="clarify-input"
            placeholder="Your answer…"
            @keydown.enter="requestAI"
          />
          <button class="btn btn-accent btn-sm" @click="requestAI" :disabled="!clarification.trim()">Continue →</button>
        </div>
      </div>

      <!-- Recommendation received -->
      <div v-else-if="aiState === 'done'" class="ai-banner green">
        <div style="display:flex; justify-content:space-between; align-items:center; gap:12px; flex-wrap:wrap;">
          <span>{{ suggestResult.rationale || 'AI has selected the most relevant segments for you.' }}</span>
          <button class="btn btn-sm" style="border:0.5px solid var(--green-bd); color:var(--green); background:var(--surface);" @click="aiState = 'idle'">Change</button>
        </div>
      </div>

      <!-- Error -->
      <div v-else-if="aiState === 'error'" class="ai-banner orange">
        <div style="display:flex; justify-content:space-between; align-items:center; gap:12px;">
          <span style="color:var(--red);">{{ aiError }}</span>
          <button class="btn btn-sm" style="border:0.5px solid var(--border2); color:var(--text2);" @click="aiState = 'idle'">Try again</button>
        </div>
      </div>
    </div>

    <!-- Role assignment note -->
    <div class="seg-role-note-banner">
      Roles are auto-assigned by income: high-income = champion, mid = swing, low = stress test. AI overrides when available.
    </div>

    <!-- Filter pills toolbar -->
    <div class="toolbar">
      <div class="toolbar-filters">
        <button
          v-for="f in FILTERS"
          :key="f.key"
          class="filter-pill"
          :class="{ on: activeFilter === f.key }"
          @click="activeFilter = f.key"
        >
          {{ f.label }}
        </button>
      </div>
      <div class="seg-counters">
        <span class="sel-badge">{{ selectedIds.size }} selected</span>
        <span class="seg-counter-divider">|</span>
        <span class="pop-badge">{{ formatPop(totalPopK) }}</span>
      </div>
    </div>

    <!-- Segment grid -->
    <div v-for="group in visibleGroups" :key="group.label">
      <div class="community-head">{{ group.label }}</div>
      <div class="seg-grid">
        <SegmentCard
          v-for="id in group.ids"
          :key="id"
          :segment="segmentData(id)"
          :selected="selectedIds.has(id)"
          :role="selectedIds.has(id) ? (segmentRoles[id] || autoRole(id)) : null"
          :ai-recommended="aiRecommendedIds.has(id)"
          @toggle="toggleSegment(id)"
        />
      </div>
    </div>

    <!-- Sticky bottom bar -->
    <div class="seg-sticky-bar">
      <button class="btn btn-secondary" @click="emit('back')">← Back</button>
      <div class="seg-sticky-right">
        <span class="seg-sticky-counter">{{ selectedIds.size }} segment{{ selectedIds.size !== 1 ? 's' : '' }} selected</span>
        <button
          class="btn btn-accent"
          :disabled="selectedIds.size < 1"
          @click="handleNext"
        >
          Run simulation ({{ selectedIds.size }})
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed } from 'vue'
import SegmentCard from './SegmentCard.vue'
import { DISPLAY_NAMES, SEGMENT_GROUPS } from '../../data/segmentDisplayNames.js'
import { suggestSegments } from '../../services/api.js'

const props = defineProps({
  stimulusData: { type: Object, required: true },
  initialSelectedIds: { type: Object, default: null }, // Set
  initialSegmentRoles: { type: Object, default: null },
})

const emit = defineEmits(['next', 'back'])

// Segment state
const selectedIds = reactive(new Set(props.initialSelectedIds || []))
const segmentRoles = reactive({ ...(props.initialSegmentRoles || {}) })

// AI state
const aiState = ref('idle') // idle | loading | question | done | error
const suggestResult = ref(null)
const clarification = ref('')
const aiError = ref('')
const aiRecommendedIds = reactive(new Set())

// Filter state
const activeFilter = ref('all')

const FILTERS = [
  { key: 'all',        label: 'All' },
  { key: 'high',       label: '$100k+' },
  { key: 'mid',        label: '$70–100k' },
  { key: 'low',        label: 'Under $70k' },
  { key: 'young',      label: 'Young & urban' },
  { key: 'family',     label: 'Family' },
]

const YOUNG_URBAN_IDS = new Set(['201', '202', '203', '204', '501', '502', '503'])
const FAMILY_IDS = new Set(['104', '105', '301', '302', '303', '401', '402', '501'])

const visibleGroups = computed(() => {
  return SEGMENT_GROUPS.map(group => {
    let ids = group.ids
    if (activeFilter.value === 'high')   ids = ids.filter(id => DISPLAY_NAMES[id]?.group === 'high')
    if (activeFilter.value === 'mid')    ids = ids.filter(id => DISPLAY_NAMES[id]?.group === 'mid')
    if (activeFilter.value === 'low')    ids = ids.filter(id => DISPLAY_NAMES[id]?.group === 'low')
    if (activeFilter.value === 'young')  ids = ids.filter(id => YOUNG_URBAN_IDS.has(id))
    if (activeFilter.value === 'family') ids = ids.filter(id => FAMILY_IDS.has(id))
    return { ...group, ids }
  }).filter(g => g.ids.length > 0)
})

const totalPopK = computed(() => {
  let total = 0
  for (const id of selectedIds) {
    total += DISPLAY_NAMES[id]?.population_k || 0
  }
  return total
})

function formatPop(k) {
  if (k >= 1000) return (k / 1000).toFixed(1) + 'M population covered'
  return k + 'k population covered'
}

function segmentData(id) {
  return {
    ...(DISPLAY_NAMES[id] || {}),
    id,
    reason: suggestResult.value?.type === 'recommendation'
      ? (suggestResult.value.segments || []).find(s => s.id === id)?.reason
      : null,
  }
}

function autoRole(id) {
  const g = DISPLAY_NAMES[id]?.group
  if (g === 'high') return 'champion'
  if (g === 'mid')  return 'swing'
  return 'stress_test'
}

function toggleSegment(id) {
  if (selectedIds.has(id)) {
    selectedIds.delete(id)
  } else {
    selectedIds.add(id)
    if (!segmentRoles[id]) {
      segmentRoles[id] = autoRole(id)
    }
  }
}

async function requestAI() {
  if (aiState.value === 'loading') return
  aiState.value = 'loading'
  aiError.value = ''
  try {
    const result = await suggestSegments({
      stimulus: props.stimulusData.stimulus,
      category: props.stimulusData.category,
      clarification: clarification.value || null,
    })
    suggestResult.value = result

    if (result.type === 'question') {
      aiState.value = 'question'
    } else if (result.type === 'recommendation') {
      aiState.value = 'done'
      // Auto-select recommended segments
      for (const seg of result.segments || []) {
        selectedIds.add(seg.id)
        segmentRoles[seg.id] = seg.role_type || autoRole(seg.id)
        aiRecommendedIds.add(seg.id)
      }
    }
  } catch (err) {
    aiError.value = err.message || 'Suggestion failed. Please try again.'
    aiState.value = 'error'
  }
}

function handleNext() {
  if (selectedIds.size < 1) return
  // Build final roles map (merge auto-roles for any without explicit role)
  const finalRoles = {}
  for (const id of selectedIds) {
    finalRoles[id] = segmentRoles[id] || autoRole(id)
  }
  emit('next', {
    selectedIds: new Set(selectedIds),
    segmentRoles: finalRoles,
  })
}
</script>

<style scoped>
.screen {
  display: flex;
  flex-direction: column;
  gap: 0;
  animation: fadeUp 0.2s ease;
  padding-bottom: 80px; /* room for sticky bar */
}

@keyframes fadeUp {
  from { opacity: 0; transform: translateY(5px); }
  to   { opacity: 1; transform: none; }
}

.screen-header {
  margin-bottom: 1.25rem;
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

/* AI Panel */
.ai-panel {
  margin-bottom: 1.25rem;
}

.ai-banner {
  border-radius: var(--radius-lg);
  padding: 1rem 1.5rem;
  font-size: 0.9375rem;
}

.ai-banner.orange {
  background: var(--accent-bg);
  border: 0.5px solid var(--accent-bd);
  color: var(--text2);
}

.ai-banner.green {
  background: var(--green-bg);
  border: 0.5px solid var(--green-bd);
  color: var(--text2);
}

.ai-question {
  background: var(--bg2);
  border: 0.5px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 1rem 1.5rem;
  margin-bottom: 1rem;
  font-size: 0.9375rem;
  color: var(--text2);
}

.ai-q-label {
  font-size: 0.75rem;
  font-weight: 500;
  color: var(--text3);
  margin-bottom: 0.5rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}

.ai-answer-row {
  display: flex;
  gap: 10px;
  margin-top: 8px;
}

.clarify-input {
  flex: 1;
  padding: 9px 14px;
  font-size: 0.9375rem;
  border: 0.5px solid var(--border2);
  border-radius: var(--radius);
  background: var(--surface);
  color: var(--text);
  font-family: inherit;
}

.clarify-input:focus {
  outline: none;
  border-color: var(--accent);
}

.ai-spinner {
  width: 16px;
  height: 16px;
  border: 2px solid var(--accent-bd);
  border-top-color: var(--accent);
  border-radius: 50%;
  animation: spin 0.7s linear infinite;
  flex-shrink: 0;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

/* Role note */
.seg-role-note-banner {
  font-size: 0.8125rem;
  color: var(--text3);
  font-style: italic;
  padding: 0.5rem 0.75rem;
  margin-bottom: 1rem;
  background: var(--bg2);
  border: 0.5px solid var(--border);
  border-radius: 8px;
}

/* Toolbar */
.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 1.25rem;
  gap: 12px;
  flex-wrap: wrap;
}

.toolbar-filters {
  display: flex;
  gap: 8px;
  align-items: center;
  flex-wrap: wrap;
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

.seg-counters {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.sel-badge {
  font-size: 0.8125rem;
  color: var(--text2);
  font-weight: 500;
}

.seg-counter-divider {
  font-size: 0.8125rem;
  color: var(--border2);
}

.pop-badge {
  font-size: 0.8125rem;
  color: var(--green);
  font-weight: 500;
}

/* Segment grid */
.community-head {
  font-size: 0.75rem;
  font-weight: 500;
  letter-spacing: 0.06em;
  color: var(--text2);
  text-transform: uppercase;
  margin: 1.25rem 0 0.75rem;
  padding-bottom: 0.375rem;
  border-bottom: 0.5px solid var(--border);
}

.seg-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(190px, 1fr));
  gap: 8px;
  margin-bottom: 0.375rem;
}

/* Sticky bottom bar */
.seg-sticky-bar {
  position: sticky;
  bottom: 0;
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 2rem;
  background: var(--bg);
  border-top: 0.5px solid var(--border);
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
  z-index: 10;
  margin: 0 -1.5rem;
}

.seg-sticky-right {
  display: flex;
  align-items: center;
  gap: 14px;
}

.seg-sticky-counter {
  font-size: 0.875rem;
  color: var(--text2);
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

.btn-sm {
  padding: 8px 16px;
  font-size: 0.8125rem;
}
</style>
