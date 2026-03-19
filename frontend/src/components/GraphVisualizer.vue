<template>
  <div class="graph-wrap">
    <div v-if="loading" class="graph-overlay">
      <div class="spinner"></div>
      <span>Loading graph…</span>
    </div>
    <div v-else-if="errorMsg" class="graph-overlay error">{{ errorMsg }}</div>

    <template v-else>
      <!-- Legend -->
      <div class="graph-legend" v-if="entityTypes.length">
        <span v-for="type in entityTypes" :key="type" class="legend-item">
          <span class="legend-dot" :style="{ background: getColorByLabel(type) }"></span>
          {{ type }}
        </span>
      </div>

      <!-- Canvas -->
      <div ref="canvasRef" class="graph-canvas">
        <!-- Top-right controls -->
        <div class="graph-controls">
          <button
            class="graph-ctrl-btn"
            :class="{ spinning: refreshing }"
            :disabled="refreshing"
            title="Refresh graph"
            @click="manualRefresh"
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"
                 stroke-linecap="round" stroke-linejoin="round" width="13" height="13">
              <polyline points="23 4 23 10 17 10"/>
              <path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/>
            </svg>
            Refresh
          </button>
          <button
            class="graph-ctrl-btn graph-ctrl-icon"
            title="Fit to screen"
            @click="fitGraphNow"
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"
                 stroke-linecap="round" stroke-linejoin="round" width="14" height="14">
              <polyline points="15 3 21 3 21 9"/>
              <polyline points="9 21 3 21 3 15"/>
              <line x1="21" y1="3" x2="14" y2="10"/>
              <line x1="3" y1="21" x2="10" y2="14"/>
            </svg>
          </button>
        </div>

        <!-- Show Edge Labels toggle -->
        <div class="graph-edge-toggle">
          <label class="toggle-switch">
            <input type="checkbox" v-model="showEdgeLabels" />
            <span class="toggle-track">
              <span class="toggle-thumb"></span>
            </span>
          </label>
          <span class="toggle-label">Show Edge Labels</span>
        </div>

        <svg ref="svgRef" class="graph-svg">
          <defs>
            <marker id="arrow" viewBox="0 -5 10 10" refX="10" refY="0"
              markerWidth="8" markerHeight="8" orient="auto">
              <path d="M0,-5L10,0L0,5" fill="#94a3b8" />
            </marker>
            <marker id="arrow-sel" viewBox="0 -5 10 10" refX="10" refY="0"
              markerWidth="8" markerHeight="8" orient="auto">
              <path d="M0,-5L10,0L0,5" fill="#60a5fa" />
            </marker>
          </defs>
          <g ref="gRef"></g>
        </svg>

        <NodeDetailSidebar
          :node="selectedNode"
          :color="selectedColor"
          @close="selectedNode = null"
        />
      </div>
    </template>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted, nextTick } from 'vue'
import * as d3 from 'd3'
import { getGraphData } from '../services/api.js'
import NodeDetailSidebar from './NodeDetailSidebar.vue'

const props = defineProps({
  projectId:     { type: String, required: true },
  activeNodes:   { type: Array, default: () => [] },
  pollingActive: { type: Boolean, default: false },
})
const emit = defineEmits(['node-selected'])

// ── Color system (mirrors Zep nodeColorPalette light mode) ────────────────────
const NODE_COLORS = [
  '#ec4899', // pink-500   (default / Entity)
  '#3b82f6', // blue-500
  '#10b981', // emerald-500
  '#f59e0b', // amber-500
  '#6366f1', // indigo-500
  '#f97316', // orange-500
  '#14b8a6', // teal-500
  '#a855f7', // purple-500
  '#06b6d4', // cyan-500
  '#84cc16', // lime-500
  '#f43f5e', // rose-500
  '#8b5cf6', // violet-500
  '#22c55e', // green-500
  '#ef4444', // red-500
]

function createLabelColorMap(types) {
  const map = new Map()
  map.set('Entity', 0)
  const sorted = [...types].filter(t => t !== 'Entity').sort()
  sorted.forEach((t, i) => map.set(t, (i + 1) % NODE_COLORS.length))
  return map
}

let colorMap = null

function getColorByLabel(label) {
  const idx = colorMap?.get(label) ?? 0
  return NODE_COLORS[idx % NODE_COLORS.length]
}

function getNodeColor(d) {
  return getColorByLabel(d.primaryLabel || d.group || 'Entity')
}

// ── Theme ─────────────────────────────────────────────────────────────────────
const THEME = {
  node: { stroke: '#0f172a', text: '#0f172a', selected: '#3b82f6' },
  link: { stroke: '#94a3b8', selected: '#60a5fa', labelBg: '#e2e8f0', labelText: '#0f172a' },
  bg:   '#f1f5f9',
}

const NODE_R = 10   // circle radius
const DR     = 80   // curve offset scale per unit of curveStrength

// ── Refs ──────────────────────────────────────────────────────────────────────
const canvasRef  = ref(null)
const svgRef     = ref(null)
const gRef       = ref(null)
const loading    = ref(true)
const refreshing = ref(false)
const errorMsg   = ref('')
const entityTypes    = ref([])
const selectedNode   = ref(null)
const showEdgeLabels = ref(true)
const selectedColor  = computed(() =>
  selectedNode.value ? getNodeColor(selectedNode.value) : NODE_COLORS[0]
)

let simulation        = null
let nodeSelection     = null
let linkLabelSelection = null
let currentZoom       = null
let currentNodes      = []
let currentSvg        = null
let resizeObserver    = null
let pollTimer         = null
let lastNodeCount     = 0
let lastEdgeCount     = 0
let currentW = 800
let currentH = 500

// ── Data adapter: backend format → triplets ───────────────────────────────────
function buildTriplets(nodes, edges) {
  const nodeMap      = new Map(nodes.map(n => [n.id, n]))
  const connectedIds = new Set()
  const triplets     = []

  for (const edge of edges) {
    const src = nodeMap.get(edge.from)
    const tgt = nodeMap.get(edge.to)
    if (!src || !tgt) continue
    connectedIds.add(src.id)
    connectedIds.add(tgt.id)
    triplets.push({
      source:   nodeToTripletNode(src),
      relation: { id: String(edge.id ?? `e-${triplets.length}`), value: edge.label, type: edge.label },
      target:   nodeToTripletNode(tgt),
    })
  }
  // Isolated nodes → virtual self-edge (filtered out in link-build step)
  for (const n of nodes) {
    if (!connectedIds.has(n.id)) {
      const tn = nodeToTripletNode(n)
      triplets.push({
        source:   tn,
        relation: { id: `isolated-${n.id}`, value: '', type: '_isolated_node_' },
        target:   tn,
      })
    }
  }
  return triplets
}

function nodeToTripletNode(n) {
  return {
    id:           n.id,
    value:        n.label,
    primaryLabel: n.group,
    // Keep original fields for NodeDetailSidebar
    label:      n.label,
    group:      n.group,
    title:      n.title,
    properties: n.properties,
  }
}

// ── Path computation (quadratic Bézier + self-loop arc) ───────────────────────
function getLinkPath(d) {
  const sx = d.source.x ?? 0, sy = d.source.y ?? 0
  const tx = d.target.x ?? 0, ty = d.target.y ?? 0

  // Self-loop: elliptic arc from one side of the node to another
  if (d.source.id === d.target.id) {
    const loopR = 25
    const ax = sx + NODE_R * 0.7,  ay = sy - NODE_R * 0.7
    const bx = sx + NODE_R,         by = sy
    d._mx = sx + loopR * 1.5
    d._my = sy - loopR * 1.5
    d._angle = 0
    return `M ${ax},${ay} A ${loopR},${loopR} 0 1,1 ${bx},${by}`
  }

  const dx = tx - sx, dy = ty - sy
  const dist = Math.sqrt(dx * dx + dy * dy) || 1

  if (d.curveStrength === 0) {
    // Straight line — endpoint offset to target circle edge
    const r  = NODE_R + 2
    const ex = tx - dx / dist * r
    const ey = ty - dy / dist * r
    d._mx    = (sx + ex) / 2
    d._my    = (sy + ey) / 2
    d._angle = Math.atan2(dy, dx) * 180 / Math.PI
    return `M ${sx},${sy} L ${ex},${ey}`
  }

  // Quadratic Bézier: offset control point along the normal
  const mx = (sx + tx) / 2
  const my = (sy + ty) / 2
  const nx = -dy / dist   // perpendicular normal x
  const ny =  dx / dist   // perpendicular normal y
  const cx = mx + nx * d.curveStrength * DR
  const cy = my + ny * d.curveStrength * DR

  // Offset endpoint towards circle edge (direction: control → target)
  const edx   = tx - cx, edy = ty - cy
  const eDist = Math.sqrt(edx * edx + edy * edy) || 1
  const r     = NODE_R + 2
  const atx   = tx - edx / eDist * r
  const aty   = ty - edy / eDist * r

  // Midpoint of quadratic Bézier at t = 0.5
  d._mx    = 0.25 * sx + 0.5 * cx + 0.25 * atx
  d._my    = 0.25 * sy + 0.5 * cy + 0.25 * aty
  d._angle = Math.atan2(ty - sy, tx - sx) * 180 / Math.PI

  return `M ${sx},${sy} Q ${cx},${cy} ${atx},${aty}`
}

// ── Zoom helpers ──────────────────────────────────────────────────────────────
function fitGraph(nodes, zoom, svg, W, H) {
  if (!nodes.length) return
  const xs = nodes.map(n => n.x ?? 0)
  const ys = nodes.map(n => n.y ?? 0)
  const minX = Math.min(...xs), maxX = Math.max(...xs)
  const minY = Math.min(...ys), maxY = Math.max(...ys)
  const gW = maxX - minX || 1
  const gH = maxY - minY || 1
  const pad   = 80
  const scale = Math.min(1.5, Math.min((W - pad) / gW, (H - pad) / gH))
  const tx    = W / 2 - scale * (minX + gW / 2)
  const ty    = H / 2 - scale * (minY + gH / 2)
  svg.transition().duration(750)
    .ease(d3.easeCubicInOut)
    .call(zoom.transform, d3.zoomIdentity.translate(tx, ty).scale(scale))
}

function zoomToNeighbourhood(clickedNode, nodes, links, zoom, svg, W, H) {
  const connectedIds = new Set([clickedNode.id])
  for (const link of links) {
    const srcId = link.source?.id ?? link.source
    const tgtId = link.target?.id ?? link.target
    if (srcId === clickedNode.id) connectedIds.add(tgtId)
    if (tgtId === clickedNode.id) connectedIds.add(srcId)
  }

  const neighbourhood = nodes.filter(n => connectedIds.has(n.id))
  const xs   = neighbourhood.map(n => n.x ?? 0)
  const ys   = neighbourhood.map(n => n.y ?? 0)
  const minX = Math.min(...xs) - 80, maxX = Math.max(...xs) + 80
  const minY = Math.min(...ys) - 80, maxY = Math.max(...ys) + 80
  const bW   = maxX - minX || 200
  const bH   = maxY - minY || 200
  const scale = Math.min(3, Math.min(W / bW, H / bH) * 0.85)
  const tx    = W / 2 - scale * (minX + bW / 2)
  const ty    = H / 2 - scale * (minY + bH / 2)

  svg.transition().duration(750)
    .ease(d3.easeCubicInOut)
    .call(zoom.transform, d3.zoomIdentity.translate(tx, ty).scale(scale))

  // Dim non-neighbourhood nodes
  nodeSelection?.select('circle')
    .attr('opacity', n => connectedIds.has(n.id) ? 1 : 0.2)
    .attr('fill',    n => n.id === clickedNode.id ? THEME.node.selected : getNodeColor(n))
  nodeSelection?.select('.node-label')
    .attr('opacity', n => connectedIds.has(n.id) ? 1 : 0.2)
}

// ── Main render ───────────────────────────────────────────────────────────────
function renderD3(data) {
  const svgEl    = svgRef.value
  const container = canvasRef.value
  const g        = d3.select(gRef.value)
  g.selectAll('*').remove()

  const W = container?.clientWidth  || container?.offsetWidth  || 800
  const H = container?.clientHeight || container?.offsetHeight || 500
  currentW = W; currentH = H

  svgEl.style.width  = W + 'px'
  svgEl.style.height = H + 'px'
  svgEl.setAttribute('width',  W)
  svgEl.setAttribute('height', H)
  svgEl.style.background = THEME.bg

  const svg = d3.select(svgEl)

  // Build color map from entity types
  colorMap = createLabelColorMap(entityTypes.value)

  // Build triplets and deduplicated node list
  const triplets = buildTriplets(data.nodes || [], data.edges || [])

  const nodeMap = new Map()
  for (const t of triplets) {
    if (!nodeMap.has(t.source.id)) nodeMap.set(t.source.id, { ...t.source })
    if (!nodeMap.has(t.target.id)) nodeMap.set(t.target.id, { ...t.target })
  }
  const nodes = [...nodeMap.values()]
  if (!nodes.length) return

  // Build links — skip _isolated_node_ self-edges
  const links = triplets
    .filter(t => t.relation.type !== '_isolated_node_')
    .map(t => ({
      source:        t.source.id,
      target:        t.target.id,
      relation:      t.relation,
      srcId:         t.source.id,
      tgtId:         t.target.id,
      curveStrength: 0,
    }))

  // Isolated node set (no edges at all)
  const connectedIds = new Set(links.flatMap(l => [l.srcId, l.tgtId]))
  const isolatedIds  = new Set(nodes.filter(n => !connectedIds.has(n.id)).map(n => n.id))

  // Multi-edge bucketing — assign symmetric curve strengths
  const linkGroups = new Map()
  for (const link of links) {
    const key = [link.srcId, link.tgtId].sort().join('||')
    if (!linkGroups.has(key)) linkGroups.set(key, [])
    linkGroups.get(key).push(link)
  }
  for (const group of linkGroups.values()) {
    const n = group.length
    group.forEach((link, i) => {
      link.curveStrength = n === 1 ? 0 : (i - (n - 1) / 2)
    })
  }

  // Zoom behaviour
  const zoom = d3.zoom()
    .scaleExtent([0.1, 5])
    .on('zoom', event => g.attr('transform', event.transform))
  svg.call(zoom)

  // Store for external controls (fit button, toggle)
  currentZoom  = zoom
  currentNodes = nodes
  currentSvg   = svg

  // ── Links ──────────────────────────────────────────────────────────────────
  const linkG    = g.append('g').attr('class', 'links')
  const linkPath = linkG.selectAll('path')
    .data(links)
    .join('path')
    .attr('fill', 'none')
    .attr('stroke', THEME.link.stroke)
    .attr('stroke-width', 1.5)
    .attr('stroke-opacity', 0.7)
    .attr('marker-end', 'url(#arrow)')

  // ── Edge labels ────────────────────────────────────────────────────────────
  const linkLabelG = g.append('g').attr('class', 'link-labels')
  const linkLabel  = linkLabelG.selectAll('text')
    .data(links.filter(l => l.relation.value))
    .join('text')
    .attr('font-size', 9)
    .attr('fill', THEME.link.labelText)
    .attr('stroke', THEME.link.labelBg)
    .attr('stroke-width', 3)
    .attr('text-anchor', 'middle')
    .attr('dominant-baseline', 'middle')
    .attr('pointer-events', 'none')
    .style('paint-order', 'stroke')
    .text(l => l.relation.value)

  linkLabelSelection = linkLabel
  linkLabelG.attr('visibility', showEdgeLabels.value ? 'visible' : 'hidden')

  // ── Nodes ──────────────────────────────────────────────────────────────────
  const nodeG = g.append('g').attr('class', 'nodes')
  const node  = nodeG.selectAll('g')
    .data(nodes)
    .join('g')
    .attr('class', 'node')
    .style('cursor', 'pointer')
    .call(
      d3.drag()
        .on('start', (event, d) => {
          if (!event.active) simulation?.alphaTarget(0.3).restart()
          d.fx = d.x; d.fy = d.y
        })
        .on('drag', (event, d) => {
          d.fx = event.x; d.fy = event.y
        })
        .on('end', (event) => {
          if (!event.active) simulation?.alphaTarget(0)
          // Intentionally keep fx/fy — node stays pinned after drag
        })
    )
    .on('click', (event, d) => {
      event.stopPropagation()
      selectedNode.value = d
      emit('node-selected', d)
      zoomToNeighbourhood(d, nodes, links, zoom, svg, W, H)
    })

  nodeSelection = node

  node.append('circle')
    .attr('r', NODE_R)
    .attr('fill', d => getNodeColor(d))
    .attr('stroke', THEME.node.stroke)
    .attr('stroke-width', 1)

  node.append('text')
    .attr('class', 'node-label')
    .attr('x', 15)
    .attr('y', '0.3em')
    .attr('font-size', 12)
    .attr('fill', THEME.node.text)
    .attr('pointer-events', 'none')
    .text(d => d.value || d.label || '')

  // Background click → reset all highlights
  svg.on('click', () => {
    selectedNode.value = null
    node.select('circle')
      .attr('opacity', 1)
      .attr('fill', d => getNodeColor(d))
    node.select('.node-label').attr('opacity', 1)
    linkPath.attr('stroke', THEME.link.stroke).attr('marker-end', 'url(#arrow)')
  })

  // ── Force simulation ───────────────────────────────────────────────────────
  simulation = d3.forceSimulation(nodes)
    .force('link',
      d3.forceLink(links).id(d => d.id).distance(200).strength(0.2)
    )
    .force('charge',
      d3.forceManyBody()
        .strength(d => isolatedIds.has(d.id) ? -500 : -3000)
        .distanceMin(20)
        .distanceMax(500)
    )
    .force('center',
      d3.forceCenter(W / 2, H / 2).strength(0.05)
    )
    .force('collide',
      d3.forceCollide().radius(50).strength(0.3).iterations(5)
    )
    .force('isolatedGravity',
      d3.forceRadial(100, W / 2, H / 2)
        .strength(d => isolatedIds.has(d.id) ? 0.15 : 0.01)
    )
    .velocityDecay(0.4)
    .alphaDecay(0.05)
    .alphaMin(0.001)
    .on('tick', () => {
      linkPath.attr('d', d => getLinkPath(d))

      linkLabel
        .attr('x', d => d._mx ?? 0)
        .attr('y', d => d._my ?? 0)
        .attr('transform', d => {
          if (d._mx == null) return null
          let angle = d._angle ?? 0
          if (angle >  90) angle -= 180
          if (angle < -90) angle += 180
          return `rotate(${angle},${d._mx},${d._my})`
        })

      node.attr('transform', d => `translate(${d.x ?? 0},${d.y ?? 0})`)
    })
    .on('end', () => fitGraph(nodes, zoom, svg, W, H))
}

// ── Data loading ──────────────────────────────────────────────────────────────
function waitForSize() {
  return new Promise(resolve => {
    let attempts = 0
    const check = () => {
      attempts++
      const el = canvasRef.value
      if (!el) { setTimeout(check, 50); return }
      void el.offsetHeight
      const w = el.clientWidth  || el.offsetWidth
      const h = el.clientHeight || el.offsetHeight
      if (w > 50 && h > 50) resolve()
      else if (attempts > 40) resolve()
      else setTimeout(check, 50)
    }
    setTimeout(check, 100)
  })
}

async function buildGraph() {
  loading.value   = true
  errorMsg.value  = ''
  selectedNode.value = null

  let data
  try {
    data = await getGraphData(props.projectId)
  } catch (e) {
    errorMsg.value = e.message || 'Failed to load graph data.'
    loading.value  = false
    return
  }

  entityTypes.value = data.entity_types || []
  lastNodeCount = (data.nodes || []).length
  lastEdgeCount = (data.edges || []).length
  loading.value = false

  await nextTick()
  await waitForSize()
  renderD3(data)
}

// ── Live polling (during simulation) ─────────────────────────────────────────
async function refreshGraph() {
  if (loading.value) return
  let data
  try {
    data = await getGraphData(props.projectId)
  } catch {
    return  // silent — don't disrupt a running simulation view
  }
  const newNodeCount = (data.nodes || []).length
  const newEdgeCount = (data.edges || []).length
  // Only re-render when Zep has added something new
  if (newNodeCount === lastNodeCount && newEdgeCount === lastEdgeCount) return
  lastNodeCount = newNodeCount
  lastEdgeCount = newEdgeCount
  entityTypes.value = data.entity_types || []
  await nextTick()
  renderD3(data)
}

async function manualRefresh() {
  if (refreshing.value || loading.value) return
  refreshing.value = true
  try {
    const data = await getGraphData(props.projectId)
    lastNodeCount = (data.nodes || []).length
    lastEdgeCount = (data.edges || []).length
    entityTypes.value = data.entity_types || []
    await nextTick()
    renderD3(data)
  } catch {
    // silent
  } finally {
    refreshing.value = false
  }
}

function fitGraphNow() {
  if (!currentSvg || !currentZoom || !currentNodes.length) return
  fitGraph(currentNodes, currentZoom, currentSvg, currentW, currentH)
}

watch(showEdgeLabels, visible => {
  if (currentSvg) {
    currentSvg.select('.link-labels').attr('visibility', visible ? 'visible' : 'hidden')
  }
})

function startPolling() {
  if (pollTimer) return
  pollTimer = setInterval(refreshGraph, 5000)
}

function stopPolling() {
  if (pollTimer) { clearInterval(pollTimer); pollTimer = null }
}

watch(() => props.pollingActive, active => {
  active ? startPolling() : stopPolling()
}, { immediate: true })

// ── activeNodes pulsing ───────────────────────────────────────────────────────
watch(() => props.activeNodes, ids => {
  if (!nodeSelection || !ids?.length) return
  nodeSelection
    .filter(d => ids.includes(d.id))
    .select('circle')
    .transition().duration(300)
    .attr('r', 18).attr('fill', '#ffbe0b')
    .attr('stroke', '#e85d04').attr('stroke-width', 3)
    .transition().delay(1200).duration(400)
    .attr('r', NODE_R).attr('fill', d => getNodeColor(d))
    .attr('stroke', THEME.node.stroke).attr('stroke-width', 1)
})

// ── Lifecycle ─────────────────────────────────────────────────────────────────
onMounted(() => {
  buildGraph()

  resizeObserver = new ResizeObserver(() => {
    if (!canvasRef.value || !svgRef.value || loading.value) return
    const W = canvasRef.value.clientWidth
    const H = canvasRef.value.clientHeight
    if (W < 10 || H < 10) return
    currentW = W; currentH = H
    const svgEl = svgRef.value
    svgEl.style.width  = W + 'px'
    svgEl.style.height = H + 'px'
    svgEl.setAttribute('width',  W)
    svgEl.setAttribute('height', H)
    simulation
      ?.force('center', d3.forceCenter(W / 2, H / 2).strength(0.05))
      ?.alpha(0.1).restart()
  })
  if (canvasRef.value) resizeObserver.observe(canvasRef.value)
})

onUnmounted(() => {
  simulation?.stop()
  resizeObserver?.disconnect()
  stopPolling()
})
</script>

<style scoped>
.graph-wrap {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  flex: 1;
  min-height: 0;
}

.graph-overlay {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.75rem;
  flex: 1;
  min-height: 200px;
  color: #778899;
  font-size: 0.875rem;
}

.graph-overlay.error {
  color: #922b21;
  background: #fdf0ee;
  border-radius: 6px;
  padding: 1rem;
}

.graph-canvas {
  position: relative;
  flex: 1;
  min-height: 0;
  border: 1px solid #e0e6ef;
  border-radius: 8px;
  background: #f1f5f9;
  overflow: hidden;
}

.graph-svg {
  display: block;
}

.graph-controls {
  position: absolute;
  top: 10px;
  right: 10px;
  z-index: 10;
  display: flex;
  align-items: center;
  gap: 6px;
}

.graph-ctrl-btn {
  display: flex;
  align-items: center;
  gap: 5px;
  padding: 0 10px;
  height: 30px;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  background: rgba(255, 255, 255, 0.9);
  backdrop-filter: blur(4px);
  color: #475569;
  font-size: 0.75rem;
  font-weight: 500;
  cursor: pointer;
  transition: background 0.15s, color 0.15s, border-color 0.15s;
  white-space: nowrap;
}

.graph-ctrl-btn.graph-ctrl-icon {
  padding: 0;
  width: 30px;
  justify-content: center;
}

.graph-ctrl-btn:hover:not(:disabled) {
  background: #fff;
  color: #3b82f6;
  border-color: #93c5fd;
}

.graph-ctrl-btn:disabled {
  cursor: default;
  opacity: 0.6;
}

.graph-ctrl-btn.spinning svg {
  animation: spin 0.7s linear infinite;
}

.graph-edge-toggle {
  position: absolute;
  top: 50px;
  right: 10px;
  z-index: 10;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 5px 12px;
  background: rgba(255, 255, 255, 0.9);
  backdrop-filter: blur(4px);
  border: 1px solid #cbd5e1;
  border-radius: 999px;
}

.toggle-label {
  font-size: 0.75rem;
  font-weight: 500;
  color: #475569;
  user-select: none;
}

.toggle-switch {
  position: relative;
  display: inline-flex;
  align-items: center;
  cursor: pointer;
}

.toggle-switch input {
  position: absolute;
  opacity: 0;
  width: 0;
  height: 0;
}

.toggle-track {
  display: block;
  width: 34px;
  height: 18px;
  border-radius: 999px;
  background: #cbd5e1;
  transition: background 0.2s;
  position: relative;
}

.toggle-switch input:checked + .toggle-track {
  background: #3b82f6;
}

.toggle-thumb {
  position: absolute;
  top: 2px;
  left: 2px;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: #fff;
  box-shadow: 0 1px 3px rgba(0,0,0,0.2);
  transition: transform 0.2s;
}

.toggle-switch input:checked + .toggle-track .toggle-thumb {
  transform: translateX(16px);
}

.graph-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem 0.875rem;
  font-size: 0.7rem;
  color: #556677;
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 0.3rem;
}

.legend-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  flex-shrink: 0;
}

.spinner {
  width: 24px;
  height: 24px;
  border: 2px solid #e0e6ef;
  border-top-color: #3b82f6;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}
</style>
