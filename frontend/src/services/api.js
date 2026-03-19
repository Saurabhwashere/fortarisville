/**
 * api.js — All HTTP and SSE communication with the Fortaris backend.
 *
 * The Vite dev server proxies /api → http://localhost:8000
 * so all paths here are relative to /api.
 */

const BASE = (import.meta.env.VITE_API_BASE || '') + '/api'

// ---------------------------------------------------------------------------
// Internal helpers
// ---------------------------------------------------------------------------

async function request(path, options = {}) {
  const response = await fetch(`${BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
    ...options,
  })

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: response.statusText }))
    throw new Error(error.detail || `HTTP ${response.status}`)
  }

  if (response.status === 204) return null
  return response.json()
}

// ---------------------------------------------------------------------------
// Wizard — Segment suggestion + direct per-segment simulation
// ---------------------------------------------------------------------------

/**
 * Ask the backend to suggest Helix segments for a given stimulus.
 *
 * @param {{ stimulus: string, category: string, clarification?: string }} payload
 * @returns {Promise<Object>} { type: "recommendation", segments: [...] } or { type: "question", question: "..." }
 */
export async function suggestSegments({ stimulus, category, clarification }) {
  return request('/suggest-segments', {
    method: 'POST',
    body: JSON.stringify({ stimulus, category, clarification: clarification || null }),
  })
}

/**
 * Stream per-segment direct simulation results via POST SSE.
 *
 * Cannot use EventSource (GET-only), so we use fetch + ReadableStream.
 * Each SSE payload is: data: {"event": "<type>", ...}\n\n
 *
 * Event types emitted to onEvent:
 *   segment_start       — { event, segment_id, segment_name }
 *   response            — { event, segment_id, respondent_index, score, text }
 *   segment_complete    — { event, segment_id, final_score, response_count }
 *   simulation_complete — { event, report: {...} }
 *   done                — { done: true }
 *
 * @param {{ stimulus, category, questions, segment_ids, respondents_per_segment, segment_roles }} payload
 * @param {Function} onEvent - Called with each parsed event object
 * @param {Function} onDone  - Called once when streaming ends (error or null)
 * @returns {AbortController} — call .abort() to cancel
 */
export function streamDirectSimulate(payload, onEvent, onDone) {
  const controller = new AbortController()

  const run = async () => {
    let response
    try {
      response = await fetch(`${BASE}/direct-simulate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
        signal: controller.signal,
      })
    } catch (err) {
      if (err.name !== 'AbortError') {
        console.error('streamDirectSimulate fetch error:', err)
        onDone(err)
      } else {
        onDone(null)
      }
      return
    }

    if (!response.ok) {
      const errBody = await response.json().catch(() => ({ detail: response.statusText }))
      console.error('streamDirectSimulate HTTP error:', errBody)
      onDone(new Error(errBody.detail || `HTTP ${response.status}`))
      return
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    const processBuffer = () => {
      const events = buffer.split('\n\n')
      buffer = events.pop() // keep incomplete tail

      for (const block of events) {
        for (const line of block.split('\n')) {
          if (!line.startsWith('data: ')) continue
          const jsonStr = line.slice(6).trim()
          if (!jsonStr) continue
          try {
            const parsed = JSON.parse(jsonStr)
            onEvent(parsed)
            if (parsed.done === true) return true
          } catch (e) {
            console.error('streamDirectSimulate parse error:', e, jsonStr)
          }
        }
      }
      return false
    }

    try {
      while (true) {
        const { done, value } = await reader.read()
        if (done) {
          if (buffer.trim()) processBuffer()
          onDone(null)
          break
        }
        buffer += decoder.decode(value, { stream: true })
        if (processBuffer()) break
      }
    } catch (err) {
      if (err.name !== 'AbortError') {
        console.error('streamDirectSimulate read error:', err)
        onDone(err)
      } else {
        onDone(null)
      }
    }
  }

  run()
  return controller
}

// ---------------------------------------------------------------------------
// Projects
// ---------------------------------------------------------------------------

/**
 * Create a new project and trigger knowledge graph construction.
 *
 * @param {string} name - Human-readable project name
 * @param {string} seedText - Scenario description text
 * @returns {Promise<Object>} Project object with id, name, status, graph
 */
export async function createProject(name, seedText, populationSize = 500, rounds = 10) {
  return request('/projects/', {
    method: 'POST',
    body: JSON.stringify({ name, seed_text: seedText, population_size: populationSize, rounds }),
  })
}

/**
 * Fetch a single project by ID including its embedded graph.
 *
 * @param {string} projectId
 * @returns {Promise<Object>} Project object
 */
export async function getProject(projectId) {
  return request(`/projects/${projectId}`)
}

/**
 * List all projects.
 *
 * @returns {Promise<Array>} Array of Project objects
 */
export async function listProjects() {
  return request('/projects/')
}

/**
 * Fetch graph data for a project in vis-network format.
 * Reads from Zep (with graph.json fallback).
 *
 * @param {string} projectId
 * @returns {Promise<Object>} { nodes, edges, entity_types, stats }
 */
export async function getGraphData(projectId) {
  return request(`/projects/${projectId}/graph-data`)
}

// ---------------------------------------------------------------------------
// Simulations
// ---------------------------------------------------------------------------

/**
 * Start a simulation run for a project. Returns immediately with a SimulationRun
 * object (status="running"); use streamSimulationStatus to follow progress.
 *
 * @param {string} projectId
 * @param {number} populationSize
 * @param {number} rounds
 * @param {string} seedText
 * @returns {Promise<Object>} SimulationRun { id, project_id, status, config }
 */
export async function runSimulation(projectId, populationSize, rounds, seedText) {
  return request('/simulations/run', {
    method: 'POST',
    body: JSON.stringify({
      project_id: projectId,
      config: {
        population_size: populationSize,
        rounds,
        seed_text: seedText,
      },
    }),
  })
}

/**
 * Fetch the completed SimulationResult. Returns 404 until the simulation finishes.
 *
 * @param {string} simulationId
 * @param {string} projectId
 * @returns {Promise<Object>} SimulationResult
 */
export async function getSimulationResult(simulationId, projectId) {
  return request(`/simulations/${simulationId}/result?project_id=${encodeURIComponent(projectId)}`)
}

/**
 * Stream simulation status updates via SSE (GET endpoint).
 *
 * The backend polls the status file and emits SSE until status is
 * "complete" or "failed", then emits {"done": true}.
 *
 * @param {string} simulationId
 * @param {string} projectId
 * @param {Function} onStatus - Called with each SimulationStatus object
 * @param {Function} onDone - Called once when streaming ends (with final status or null)
 * @returns {Function} cleanup function — call to close the EventSource
 */
export function streamSimulationStatus(simulationId, projectId, onStatus, onDone) {
  const url = `${BASE}/simulations/${simulationId}/status?project_id=${encodeURIComponent(projectId)}`
  const es = new EventSource(url)

  let lastStatus = null

  es.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data)
      if (data.done === true) {
        es.close()
        onDone(lastStatus)
        return
      }
      lastStatus = data
      onStatus(data)
    } catch (err) {
      console.error('streamSimulationStatus parse error:', err)
    }
  }

  es.onerror = (err) => {
    console.error('streamSimulationStatus SSE error:', err)
    es.close()
    onDone(lastStatus)
  }

  return () => es.close()
}

// ---------------------------------------------------------------------------
// Reports
// ---------------------------------------------------------------------------

/**
 * Check whether a report result exists for a simulation.
 *
 * @param {string} simulationId
 * @param {string} projectId
 * @returns {Promise<Object>} Report metadata
 */
export async function getSimulationReportMeta(simulationId, projectId) {
  return request(`/reports/${simulationId}?project_id=${encodeURIComponent(projectId)}`)
}

/**
 * Stream a generated report via POST SSE.
 *
 * Uses fetch (not EventSource) because the endpoint is a POST.
 * Each SSE event is: data: {"chunk": "...", "done": false}
 * Final event:        data: {"chunk": "", "done": true}
 *
 * @param {string} simulationId
 * @param {string} projectId
 * @param {Function} onChunk - Called with each text chunk string
 * @param {Function} onDone  - Called when streaming is complete (or on error)
 * @returns {AbortController} — call .abort() to cancel
 */
export function streamReport(simulationId, projectId, onChunk, onDone) {
  const controller = new AbortController()

  const run = async () => {
    let response
    try {
      response = await fetch(`${BASE}/reports/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ simulation_id: simulationId, project_id: projectId }),
        signal: controller.signal,
      })
    } catch (err) {
      if (err.name !== 'AbortError') {
        console.error('streamReport fetch error:', err)
      }
      onDone()
      return
    }

    if (!response.ok) {
      const errBody = await response.json().catch(() => ({ detail: response.statusText }))
      console.error('streamReport HTTP error:', errBody)
      onDone(new Error(errBody.detail || `HTTP ${response.status}`))
      return
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    const processBuffer = () => {
      // SSE events are separated by double newlines
      const events = buffer.split('\n\n')
      // Keep the last (potentially incomplete) segment in the buffer
      buffer = events.pop()

      for (const event of events) {
        const lines = event.split('\n')
        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const jsonStr = line.slice(6).trim()
            if (!jsonStr) continue
            try {
              const parsed = JSON.parse(jsonStr)
              if (parsed.done === true) {
                onDone(parsed.error ? new Error(parsed.error) : null)
                return true // signal done
              }
              if (parsed.chunk) {
                onChunk(parsed.chunk)
              }
            } catch (e) {
              console.error('streamReport parse error:', e, jsonStr)
            }
          }
        }
      }
      return false
    }

    try {
      while (true) {
        const { done, value } = await reader.read()
        if (done) {
          // Flush remaining buffer
          if (buffer.trim()) {
            processBuffer()
          }
          onDone(null)
          break
        }
        buffer += decoder.decode(value, { stream: true })
        const finished = processBuffer()
        if (finished) break
      }
    } catch (err) {
      if (err.name !== 'AbortError') {
        console.error('streamReport read error:', err)
        onDone(err)
      } else {
        onDone(null)
      }
    }
  }

  run()
  return controller
}
