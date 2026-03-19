<template>
  <div class="graph-panel">
    <div class="panel-header">
      <span class="panel-title">Knowledge Graph</span>
      <div class="header-tools">
        <button class="tool-btn" @click="toggleEdgeLabels" :class="{ active: showEdgeLabels }" title="Toggle edge labels">
          <span class="btn-text">Labels</span>
        </button>
        <button class="tool-btn" @click="$emit('refresh')" :disabled="loading" title="Refresh graph">
          <span class="icon-refresh" :class="{ spinning: loading }">↻</span>
        </button>
      </div>
    </div>

    <div class="graph-container" ref="container">

      <!-- Empty state -->
      <div v-if="!graphData && !loading" class="graph-empty">
        <div class="empty-icon">⬡</div>
        <div class="empty-text">Graph building in progress…</div>
      </div>

      <!-- Building hint -->
      <div v-if="isSimulating" class="graph-hint building-hint">
        <div class="hint-pulse"></div>
        Graph updating with simulation activity
      </div>

      <!-- SVG canvas -->
      <svg ref="svgEl" class="graph-svg" v-show="graphData">
        <defs>
          <marker
            v-for="color in markerColors"
            :key="color.id"
            :id="color.id"
            markerWidth="8"
            markerHeight="8"
            refX="12"
            refY="3"
            orient="auto"
          >
            <path d="M0,0 L0,6 L8,3 z" :fill="color.value" opacity="0.8" />
          </marker>
        </defs>

        <g ref="graphGroup">
          <!-- Edges -->
          <g class="edges-layer">
            <g v-for="edge in renderedEdges" :key="edge.id" @click.stop="selectEdge(edge)" class="edge-group">
              <path
                :d="edge.path"
                :stroke="edge.isSelfLoop ? '#888' : '#4a5568'"
                stroke-width="1.5"
                fill="none"
                :opacity="selectedItem?.id === edge.id ? 1 : 0.6"
                :marker-end="edge.isSelfLoop ? '' : `url(#arrow-${edge.strokeKey})`"
                class="edge-path"
                :class="{ selected: selectedItem?.id === edge.id }"
              />
              <text
                v-if="showEdgeLabels && !edge.isSelfLoop"
                :x="edge.labelX"
                :y="edge.labelY"
                class="edge-label"
                text-anchor="middle"
                dominant-baseline="middle"
              >{{ edge.label }}</text>
            </g>
          </g>

          <!-- Nodes -->
          <g class="nodes-layer">
            <g
              v-for="node in renderedNodes"
              :key="node.id"
              :transform="`translate(${node.x || 0},${node.y || 0})`"
              @click.stop="selectNode(node)"
              class="node-group"
              :class="{ selected: selectedItem?.id === node.id }"
            >
              <circle
                :r="node.radius"
                :fill="node.color"
                :stroke="selectedItem?.id === node.id ? '#fff' : node.color"
                stroke-width="2"
                :opacity="selectedItem && selectedItem.id !== node.id ? 0.5 : 0.9"
              />
              <text
                class="node-label"
                text-anchor="middle"
                dominant-baseline="middle"
                :font-size="node.labelSize"
                :fill="node.radius > 14 ? '#fff' : '#ccc'"
                :y="node.radius + 12"
                pointer-events="none"
              >{{ node.label }}</text>
            </g>
          </g>
        </g>
      </svg>

      <!-- Legend -->
      <div v-if="graphData && entityTypes.length" class="graph-legend">
        <div v-for="type in entityTypes" :key="type.name" class="legend-item">
          <span class="legend-dot" :style="{ background: type.color }"></span>
          <span class="legend-label">{{ type.name }}</span>
        </div>
      </div>

      <!-- Detail panel -->
      <div v-if="selectedItem" class="detail-panel">
        <div class="detail-header">
          <span class="detail-title">{{ selectedItem.type === 'node' ? 'Entity' : 'Relationship' }}</span>
          <button class="detail-close" @click="clearSelection">×</button>
        </div>

        <!-- Node detail -->
        <div v-if="selectedItem.type === 'node'" class="detail-content">
          <div class="detail-name">{{ selectedItem.data.name }}</div>
          <div class="detail-badge" :style="{ background: selectedItem.color }">{{ selectedItem.entityType }}</div>

          <div v-if="selectedItem.data.summary" class="detail-summary">
            {{ selectedItem.data.summary }}
          </div>

          <div v-if="selectedItem.data.labels?.length" class="detail-labels">
            <span v-for="lbl in selectedItem.data.labels" :key="lbl" class="detail-label-tag">{{ lbl }}</span>
          </div>
        </div>

        <!-- Edge detail -->
        <div v-else class="detail-content">
          <div v-if="selectedItem.data.isSelfLoopGroup" class="detail-self-loops">
            <div class="detail-name">{{ selectedItem.data.source_name }} — Self-relations</div>
            <div class="self-loop-count">{{ selectedItem.data.selfLoopCount }} relationships</div>
            <div class="self-loops-list">
              <div v-for="(loop, i) in selectedItem.data.selfLoopEdges?.slice(0, 5)" :key="i" class="self-loop-fact">
                <span class="loop-label">{{ loop.name || 'RELATED' }}</span>
                <span v-if="loop.fact" class="loop-fact">{{ loop.fact?.slice(0, 120) }}</span>
              </div>
            </div>
          </div>
          <div v-else>
            <div class="detail-edge-rel">
              {{ selectedItem.data.source_name }}
              <span class="edge-arrow">→</span>
              {{ selectedItem.data.name || 'RELATED_TO' }}
              <span class="edge-arrow">→</span>
              {{ selectedItem.data.target_name }}
            </div>
            <div v-if="selectedItem.data.fact" class="detail-fact">
              "{{ selectedItem.data.fact }}"
            </div>
          </div>
        </div>
      </div>

    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted, nextTick } from 'vue'
import * as d3 from 'd3'

const props = defineProps({
  graphData: {
    type: Object,
    default: null,
    // Expected: { nodes: [{uuid, name, entity_type, summary, labels}], edges: [{uuid, name, source_uuid, target_uuid, fact}] }
  },
  isSimulating: {
    type: Boolean,
    default: false,
  },
  loading: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits(['refresh', 'node-selected'])

// Refs
const container = ref(null)
const svgEl = ref(null)
const graphGroup = ref(null)
const showEdgeLabels = ref(false)
const selectedItem = ref(null)

// D3 simulation state
let simulation = null
let zoomBehavior = null

// Reactive computed state
const renderedNodes = ref([])
const renderedEdges = ref([])
const entityTypes = ref([])

// Entity type → color mapping
const TYPE_COLORS = {
  Person: '#4a90d9',
  Organization: '#7b6fda',
  Location: '#4caf7d',
  Event: '#e8a03a',
  Product: '#e85d26',
  Policy: '#c85050',
  Concept: '#5ba3c9',
  Media: '#9b7fd4',
  default: '#8899aa',
}

const markerColors = computed(() => {
  const colors = new Set(renderedEdges.value.map(e => e.strokeKey))
  return [...colors].map(id => ({
    id: `arrow-${id}`,
    value: '#4a5568',
  }))
})

function getEntityColor(entityType) {
  return TYPE_COLORS[entityType] || TYPE_COLORS.default
}

function toggleEdgeLabels() {
  showEdgeLabels.value = !showEdgeLabels.value
}

function selectNode(node) {
  selectedItem.value = {
    id: node.id,
    type: 'node',
    color: node.color,
    entityType: node.entityType,
    data: node.data,
  }
  emit('node-selected', node.data)
}

function selectEdge(edge) {
  selectedItem.value = {
    id: edge.id,
    type: 'edge',
    data: edge.data,
  }
}

function clearSelection() {
  selectedItem.value = null
}

// Build graph from graphData
function buildGraph() {
  if (!props.graphData) return

  const { nodes = [], edges = [] } = props.graphData

  // Deduplicate entity types
  const typeSet = new Map()
  nodes.forEach(n => {
    const t = n.entity_type || 'Concept'
    if (!typeSet.has(t)) typeSet.set(t, getEntityColor(t))
  })
  entityTypes.value = [...typeSet.entries()].map(([name, color]) => ({ name, color }))

  // Map nodes
  const nodeMap = new Map()
  const d3Nodes = nodes.map(n => {
    const entityType = n.entity_type || 'Concept'
    const color = getEntityColor(entityType)
    const node = {
      id: n.uuid || n.id || n.name,
      label: n.name?.slice(0, 20) || 'Unknown',
      data: n,
      entityType,
      color,
      radius: 10 + Math.min((n.labels?.length || 0) * 2, 8),
      labelSize: 9,
      x: Math.random() * 600 + 100,
      y: Math.random() * 400 + 100,
    }
    nodeMap.set(node.id, node)
    return node
  })

  // Separate self-loops from regular edges, group self-loops by node
  const selfLoopGroups = new Map()
  const regularEdges = []

  edges.forEach(e => {
    const src = e.source_uuid || e.source
    const tgt = e.target_uuid || e.target
    if (src === tgt) {
      if (!selfLoopGroups.has(src)) selfLoopGroups.set(src, [])
      selfLoopGroups.get(src).push(e)
    } else {
      regularEdges.push(e)
    }
  })

  // Build D3 link objects from regular edges
  // Count edges between same pair for curvature
  const edgePairCount = new Map()
  const d3Links = regularEdges.map(e => {
    const srcId = e.source_uuid || e.source
    const tgtId = e.target_uuid || e.target
    const key = [srcId, tgtId].sort().join('|')
    const count = (edgePairCount.get(key) || 0) + 1
    edgePairCount.set(key, count)
    return {
      id: e.uuid || `edge-${srcId}-${tgtId}-${count}`,
      source: srcId,
      target: tgtId,
      label: e.name || 'RELATED_TO',
      fact: e.fact || '',
      data: {
        ...e,
        source_name: nodeMap.get(srcId)?.label || srcId,
        target_name: nodeMap.get(tgtId)?.label || tgtId,
      },
      pairCount: count,
    }
  })

  // Add self-loop group synthetic nodes/edges
  const selfLoopEdges = []
  selfLoopGroups.forEach((loops, nodeId) => {
    selfLoopEdges.push({
      id: `selfloop-${nodeId}`,
      source: nodeId,
      target: nodeId,
      isSelfLoop: true,
      data: {
        isSelfLoopGroup: true,
        source_name: nodeMap.get(nodeId)?.label || nodeId,
        selfLoopCount: loops.length,
        selfLoopEdges: loops,
      },
    })
  })

  // Run D3 force simulation
  runSimulation(d3Nodes, d3Links, selfLoopEdges, nodeMap, edgePairCount)
}

function runSimulation(d3Nodes, d3Links, selfLoopEdges, nodeMap, edgePairCount) {
  if (simulation) simulation.stop()

  const svgElem = svgEl.value
  if (!svgElem) return

  const width = svgElem.clientWidth || 700
  const height = svgElem.clientHeight || 500

  // Dynamic link force based on edge count
  const numEdges = d3Links.length
  const linkDistance = numEdges > 50 ? 80 : numEdges > 20 ? 100 : 130

  simulation = d3.forceSimulation(d3Nodes)
    .force('link', d3.forceLink(d3Links)
      .id(d => d.id)
      .distance(linkDistance)
      .strength(0.5)
    )
    .force('charge', d3.forceManyBody().strength(-200))
    .force('center', d3.forceCenter(width / 2, height / 2))
    .force('collision', d3.forceCollide().radius(d => d.radius + 15))
    .on('tick', () => {
      updateEdgePaths(d3Nodes, d3Links, selfLoopEdges, nodeMap, edgePairCount)
      renderedNodes.value = [...d3Nodes]
    })

  // Setup zoom
  if (zoomBehavior) {
    d3.select(svgElem).on('.zoom', null)
  }

  zoomBehavior = d3.zoom()
    .scaleExtent([0.2, 3])
    .on('zoom', (event) => {
      if (graphGroup.value) {
        graphGroup.value.setAttribute('transform', event.transform)
      }
    })

  d3.select(svgElem)
    .call(zoomBehavior)
    .on('click', clearSelection)

  // Drag behavior
  const dragBehavior = d3.drag()
    .on('start', (event, d) => {
      if (!event.active) simulation.alphaTarget(0.3).restart()
      d.fx = d.x
      d.fy = d.y
    })
    .on('drag', (event, d) => {
      d.fx = event.x
      d.fy = event.y
    })
    .on('end', (event, d) => {
      if (!event.active) simulation.alphaTarget(0)
      d.fx = null
      d.fy = null
    })

  // Apply drag to node groups via d3 selection
  nextTick(() => {
    if (graphGroup.value) {
      d3.select(graphGroup.value).selectAll('.node-group')
        .data(d3Nodes)
        .call(dragBehavior)
    }
  })
}

function updateEdgePaths(d3Nodes, d3Links, selfLoopEdges, nodeMap, edgePairCount) {
  const nodeById = new Map(d3Nodes.map(n => [n.id, n]))

  // Track which pair+index we're on for curvature offset
  const pairIndex = new Map()

  const edges = d3Links.map(link => {
    const src = typeof link.source === 'object' ? link.source : nodeById.get(link.source)
    const tgt = typeof link.target === 'object' ? link.target : nodeById.get(link.target)

    if (!src || !tgt) return null

    const key = [src.id, tgt.id].sort().join('|')
    const total = edgePairCount.get(key) || 1
    const idx = (pairIndex.get(key) || 0)
    pairIndex.set(key, idx + 1)

    // Multi-edge curvature: offset based on index within pair
    let path, labelX, labelY
    if (total === 1) {
      // Straight line
      path = `M ${src.x} ${src.y} L ${tgt.x} ${tgt.y}`
      labelX = (src.x + tgt.x) / 2
      labelY = (src.y + tgt.y) / 2
    } else {
      // Quadratic bezier with curvature based on index
      const curvature = (idx - (total - 1) / 2) * 40
      const mx = (src.x + tgt.x) / 2
      const my = (src.y + tgt.y) / 2
      const dx = tgt.x - src.x
      const dy = tgt.y - src.y
      const len = Math.sqrt(dx * dx + dy * dy) || 1
      const cx = mx + (curvature * -dy) / len
      const cy = my + (curvature * dx) / len
      path = `M ${src.x} ${src.y} Q ${cx} ${cy} ${tgt.x} ${tgt.y}`
      labelX = cx
      labelY = cy
    }

    return {
      id: link.id,
      path,
      label: link.label?.slice(0, 20) || '',
      labelX,
      labelY,
      strokeKey: 'default',
      isSelfLoop: false,
      data: link.data,
    }
  }).filter(Boolean)

  // Self-loops as small circles near the node
  const selfLoops = selfLoopEdges.map(sl => {
    const node = nodeById.get(typeof sl.source === 'object' ? sl.source.id : sl.source)
    if (!node) return null
    const r = (node.radius || 12) + 10
    const cx = (node.x || 0) + r
    const cy = (node.y || 0) - r
    // Small circle as self-loop indicator
    const path = `M ${node.x} ${node.y - node.radius} A ${r} ${r} 0 1 1 ${node.x + 0.1} ${node.y - node.radius}`
    return {
      id: sl.id,
      path,
      label: `${sl.data.selfLoopCount} self`,
      labelX: cx,
      labelY: cy - r - 4,
      strokeKey: 'self',
      isSelfLoop: true,
      data: sl.data,
    }
  }).filter(Boolean)

  renderedEdges.value = [...edges, ...selfLoops]
}

// Watch for graph data changes
watch(() => props.graphData, (newData) => {
  if (newData) {
    nextTick(() => buildGraph())
  }
}, { immediate: true, deep: false })

// Handle resize
let resizeObserver = null
onMounted(() => {
  if (container.value) {
    resizeObserver = new ResizeObserver(() => {
      if (props.graphData && simulation) {
        const svg = svgEl.value
        if (svg) {
          simulation.force('center', d3.forceCenter(svg.clientWidth / 2, svg.clientHeight / 2))
          simulation.alpha(0.1).restart()
        }
      }
    })
    resizeObserver.observe(container.value)
  }
})

onUnmounted(() => {
  if (simulation) simulation.stop()
  if (resizeObserver) resizeObserver.disconnect()
})
</script>

<style scoped>
.graph-panel {
  display: flex;
  flex-direction: column;
  width: 100%;
  height: 100%;
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: var(--radius-lg);
  overflow: hidden;
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0.625rem 1rem;
  border-bottom: 0.5px solid var(--border);
  flex-shrink: 0;
}

.panel-title {
  font-size: 0.8125rem;
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--text2);
  text-transform: uppercase;
}

.header-tools {
  display: flex;
  gap: 0.5rem;
}

.tool-btn {
  background: none;
  border: 1px solid var(--border);
  color: var(--text3);
  font-size: 0.8rem;
  padding: 0.2rem 0.55rem;
  border-radius: 4px;
  cursor: pointer;
  transition: color 0.15s, border-color 0.15s;
}

.tool-btn:hover, .tool-btn.active {
  color: var(--accent);
  border-color: var(--accent);
}

.tool-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.icon-refresh {
  display: inline-block;
}

.icon-refresh.spinning {
  animation: spin 0.8s linear infinite;
}

@keyframes spin { to { transform: rotate(360deg); } }

.graph-container {
  flex: 1;
  position: relative;
  overflow: hidden;
  min-height: 0;
}

.graph-empty {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 0.75rem;
  color: var(--text3);
}

.empty-icon {
  font-size: 2.5rem;
  opacity: 0.3;
}

.empty-text {
  font-size: 0.875rem;
}

.graph-hint {
  position: absolute;
  bottom: 1rem;
  left: 50%;
  transform: translateX(-50%);
  display: flex;
  align-items: center;
  gap: 0.5rem;
  background: rgba(0, 0, 0, 0.6);
  color: rgba(255, 255, 255, 0.7);
  font-size: 0.75rem;
  padding: 0.35rem 0.875rem;
  border-radius: 100px;
  backdrop-filter: blur(4px);
  z-index: 5;
}

.hint-pulse {
  width: 6px;
  height: 6px;
  background: var(--accent);
  border-radius: 50%;
  animation: pulse 1.5s ease-in-out infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.4; transform: scale(0.7); }
}

.graph-svg {
  width: 100%;
  height: 100%;
  cursor: grab;
}

.graph-svg:active {
  cursor: grabbing;
}

/* Nodes */
.node-group {
  cursor: pointer;
}

.node-group.selected circle {
  filter: drop-shadow(0 0 6px rgba(255, 255, 255, 0.4));
}

.node-label {
  font-family: inherit;
  user-select: none;
  pointer-events: none;
}

/* Edges */
.edge-group {
  cursor: pointer;
}

.edge-path {
  transition: opacity 0.15s;
}

.edge-path.selected {
  stroke: #fff !important;
  stroke-width: 2.5 !important;
}

.edge-label {
  font-size: 9px;
  fill: rgba(255, 255, 255, 0.4);
  font-family: inherit;
  pointer-events: none;
  user-select: none;
}

/* Legend */
.graph-legend {
  position: absolute;
  bottom: 0.75rem;
  right: 0.75rem;
  background: rgba(0, 0, 0, 0.5);
  backdrop-filter: blur(4px);
  border: 0.5px solid rgba(255, 255, 255, 0.1);
  border-radius: 6px;
  padding: 0.5rem 0.75rem;
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  max-height: 180px;
  overflow-y: auto;
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 0.4rem;
}

.legend-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.legend-label {
  font-size: 0.6875rem;
  color: rgba(255, 255, 255, 0.6);
}

/* Detail panel */
.detail-panel {
  position: absolute;
  top: 0;
  right: 0;
  width: 240px;
  height: 100%;
  background: rgba(18, 22, 30, 0.95);
  border-left: 0.5px solid var(--border);
  backdrop-filter: blur(8px);
  overflow-y: auto;
  z-index: 10;
  display: flex;
  flex-direction: column;
}

.detail-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0.75rem 1rem;
  border-bottom: 0.5px solid var(--border);
  flex-shrink: 0;
}

.detail-title {
  font-size: 0.75rem;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--text3);
}

.detail-close {
  background: none;
  border: none;
  color: var(--text3);
  font-size: 1.125rem;
  cursor: pointer;
  line-height: 1;
}

.detail-content {
  padding: 1rem;
  display: flex;
  flex-direction: column;
  gap: 0.625rem;
}

.detail-name {
  font-size: 0.9375rem;
  font-weight: 600;
  color: var(--text);
  line-height: 1.4;
}

.detail-badge {
  display: inline-block;
  font-size: 0.6875rem;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: #fff;
  padding: 0.15rem 0.5rem;
  border-radius: 3px;
  align-self: flex-start;
}

.detail-summary {
  font-size: 0.8125rem;
  color: var(--text2);
  line-height: 1.55;
}

.detail-labels {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
}

.detail-label-tag {
  font-size: 0.6875rem;
  font-weight: 500;
  color: var(--text3);
  background: rgba(255, 255, 255, 0.06);
  border: 0.5px solid var(--border);
  padding: 0.15rem 0.5rem;
  border-radius: 3px;
}

.detail-edge-rel {
  font-size: 0.875rem;
  color: var(--text2);
  line-height: 1.6;
}

.edge-arrow {
  color: var(--text3);
  margin: 0 0.25rem;
}

.detail-fact {
  font-size: 0.8125rem;
  color: var(--text3);
  font-style: italic;
  line-height: 1.55;
}

.detail-self-loops {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.self-loop-count {
  font-size: 0.75rem;
  color: var(--text3);
}

.self-loops-list {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.self-loop-fact {
  background: rgba(255, 255, 255, 0.04);
  border-radius: 4px;
  padding: 0.5rem;
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
}

.loop-label {
  font-size: 0.6875rem;
  font-weight: 600;
  color: var(--accent);
  text-transform: uppercase;
  letter-spacing: 0.04em;
}

.loop-fact {
  font-size: 0.75rem;
  color: var(--text3);
  line-height: 1.5;
}
</style>
