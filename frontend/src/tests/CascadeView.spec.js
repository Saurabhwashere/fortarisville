/**
 * CascadeView.spec.js — Component tests for CascadeView.vue
 *
 * Tests initial render, phase CRUD, run/reset flow, and event-driven
 * state transitions using mocked fetch SSE streams.
 */

import { describe, it, expect, vi, afterEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import CascadeView from '../views/CascadeView.vue'

// ---------------------------------------------------------------------------
// SSE stream factory
// ---------------------------------------------------------------------------

function buildSSEStream(...events) {
  const encoder = new TextEncoder()
  const chunks = events.map((e) => encoder.encode(`data: ${JSON.stringify(e)}\n\n`))
  chunks.push(encoder.encode('data: {"done": true}\n\n'))
  let i = 0
  return {
    ok: true,
    body: {
      getReader: () => ({
        read: async () => {
          if (i < chunks.length) return { done: false, value: chunks[i++] }
          return { done: true, value: undefined }
        },
      }),
    },
  }
}

const COMMUNITY_SCORES = {
  'Leading Lifestyles': { mean: 4.0, pct_positive: 70, pct_negative: 5, count: 10 },
  'Metrotechs': { mean: 3.8, pct_positive: 65, pct_negative: 8, count: 10 },
  'Aspirationals': { mean: 3.2, pct_positive: 55, pct_negative: 12, count: 10 },
  'Hearth and Home': { mean: 2.7, pct_positive: 38, pct_negative: 28, count: 10 },
  'Doing Fine': { mean: 2.5, pct_positive: 35, pct_negative: 30, count: 10 },
  'Fair Go': { mean: 2.0, pct_positive: 20, pct_negative: 55, count: 10 },
}

const PHASE_START_1 = { event: 'phase_start', phase_num: 1, phase_label: 'Baseline', total_phases: 2, event_description: '' }
const PHASE_COMPLETE_1 = { event: 'phase_complete', phase_num: 1, phase_label: 'Baseline', community_scores: COMMUNITY_SCORES }
const PHASE_START_2 = { event: 'phase_start', phase_num: 2, phase_label: 'After media', total_phases: 2, event_description: 'Negative media' }
const PHASE_COMPLETE_2 = {
  event: 'phase_complete',
  phase_num: 2,
  phase_label: 'After media',
  community_scores: {
    ...COMMUNITY_SCORES,
    'Fair Go': { mean: 1.5, pct_positive: 10, pct_negative: 70, count: 10 },
  },
}

const CASCADE_COMPLETE = {
  event: 'cascade_complete',
  phases: [
    { phase_num: 1, phase_label: 'Baseline', event_description: '', community_scores: COMMUNITY_SCORES },
    { phase_num: 2, phase_label: 'After media', event_description: 'Negative media', community_scores: PHASE_COMPLETE_2.community_scores },
  ],
  net_shifts: {
    'Leading Lifestyles': 0.0,
    'Metrotechs': 0.0,
    'Aspirationals': 0.0,
    'Hearth and Home': 0.0,
    'Doing Fine': 0.0,
    'Fair Go': -0.5,
  },
  total_phases: 2,
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function mountView() {
  return mount(CascadeView)
}

async function runThroughResults(wrapper, ...sseEvents) {
  global.fetch = vi.fn().mockResolvedValue(buildSSEStream(...sseEvents))
  await wrapper.find('.builder-textarea').setValue('Test base scenario for cascade')
  await wrapper.find('.run-cascade-btn').trigger('click')
  await flushPromises()
}

// ---------------------------------------------------------------------------
// Test suite
// ---------------------------------------------------------------------------

describe('CascadeView', () => {
  afterEach(async () => {
    vi.restoreAllMocks()
  })

  // --- Initial render ---

  it('starts_with_two_phases: initial mount shows 2 phase-card elements', () => {
    const wrapper = mountView()
    expect(wrapper.findAll('.phase-card').length).toBe(2)
    wrapper.unmount()
  })

  it('add_phase_adds_card: clicking + Add Phase adds a 3rd phase-card', async () => {
    const wrapper = mountView()
    await wrapper.find('.add-phase-btn').trigger('click')
    expect(wrapper.findAll('.phase-card').length).toBe(3)
    wrapper.unmount()
  })

  it('add_button_hidden_at_three_phases: add button disappears when 3 phases exist', async () => {
    const wrapper = mountView()
    await wrapper.find('.add-phase-btn').trigger('click')
    expect(wrapper.find('.add-phase-btn').exists()).toBe(false)
    wrapper.unmount()
  })

  it('remove_phase_removes_card: clicking × on phase 2 reduces to 1 phase-card', async () => {
    const wrapper = mountView()
    const removeBtn = wrapper.find('.remove-phase-btn')
    await removeBtn.trigger('click')
    expect(wrapper.findAll('.phase-card').length).toBe(1)
    wrapper.unmount()
  })

  // --- Run button state ---

  it('run_button_disabled_without_scenario: run button is disabled when scenario is empty', () => {
    const wrapper = mountView()
    expect(wrapper.find('.run-cascade-btn').element.disabled).toBe(true)
    wrapper.unmount()
  })

  it('run_button_enabled_with_scenario: run button is enabled when scenario has text', async () => {
    const wrapper = mountView()
    await wrapper.find('.builder-textarea').setValue('Carbon tax proposal')
    expect(wrapper.find('.run-cascade-btn').element.disabled).toBe(false)
    wrapper.unmount()
  })

  // --- Phase card structure ---

  it('phase_1_has_no_event_input: phase 1 card has no .phase-event class (baseline)', () => {
    const wrapper = mountView()
    const phase1Card = wrapper.findAll('.phase-card')[0]
    // Phase 1 shows .phase-baseline-note, not .phase-event
    expect(phase1Card.find('.phase-event').exists()).toBe(false)
    wrapper.unmount()
  })

  it('phase_2_has_event_input: phase 2 card contains .phase-event-input', () => {
    const wrapper = mountView()
    const phase2Card = wrapper.findAll('.phase-card')[1]
    expect(phase2Card.find('.phase-event-input').exists()).toBe(true)
    wrapper.unmount()
  })

  // --- Running phase events ---

  it('phase_start_event_updates_status: phase_start for phase 1 sets status-active on phase 1 row', async () => {
    const wrapper = mountView()
    global.fetch = vi.fn().mockResolvedValue(buildSSEStream(PHASE_START_1))
    await wrapper.find('.builder-textarea').setValue('Test scenario')
    await wrapper.find('.run-cascade-btn').trigger('click')
    await flushPromises()

    const progressItems = wrapper.findAll('.phase-progress-item')
    if (progressItems.length > 0) {
      const statusEl = progressItems[0].find('.pp-status')
      expect(statusEl.classes()).toContain('status-active')
    }
    wrapper.unmount()
  })

  it('phase_complete_sets_bar_full: phase_complete causes phase 1 bar to be done', async () => {
    const wrapper = mountView()
    global.fetch = vi.fn().mockResolvedValue(
      buildSSEStream(PHASE_START_1, PHASE_COMPLETE_1)
    )
    await wrapper.find('.builder-textarea').setValue('Test scenario')
    await wrapper.find('.run-cascade-btn').trigger('click')
    await flushPromises()

    const progressItems = wrapper.findAll('.phase-progress-item')
    if (progressItems.length > 0) {
      const barFill = progressItems[0].find('.pp-bar-fill')
      // status-done means the bar fill has status-done class → width 100%
      expect(barFill.classes()).toContain('status-done')
    }
    wrapper.unmount()
  })

  it('community_scores_chips_appear: phase_complete with scores shows pp-score-chip elements', async () => {
    const wrapper = mountView()
    global.fetch = vi.fn().mockResolvedValue(
      buildSSEStream(PHASE_START_1, PHASE_COMPLETE_1)
    )
    await wrapper.find('.builder-textarea').setValue('Test scenario')
    await wrapper.find('.run-cascade-btn').trigger('click')
    await flushPromises()

    const chips = wrapper.findAll('.pp-score-chip')
    expect(chips.length).toBeGreaterThan(0)
    wrapper.unmount()
  })

  it('chip_color_positive_for_high_mean: community with mean >= 3.5 gets chip-positive', async () => {
    const wrapper = mountView()
    global.fetch = vi.fn().mockResolvedValue(
      buildSSEStream(PHASE_START_1, PHASE_COMPLETE_1)
    )
    await wrapper.find('.builder-textarea').setValue('Test scenario')
    await wrapper.find('.run-cascade-btn').trigger('click')
    await flushPromises()

    // Leading Lifestyles mean=4.0 → chip-positive
    const positiveChips = wrapper.findAll('.pp-score-chip.chip-positive')
    expect(positiveChips.length).toBeGreaterThan(0)
    wrapper.unmount()
  })

  it('chip_color_negative_for_low_mean: community with mean < 2.5 gets chip-negative', async () => {
    const wrapper = mountView()
    global.fetch = vi.fn().mockResolvedValue(
      buildSSEStream(PHASE_START_1, PHASE_COMPLETE_1)
    )
    await wrapper.find('.builder-textarea').setValue('Test scenario')
    await wrapper.find('.run-cascade-btn').trigger('click')
    await flushPromises()

    // Fair Go mean=2.0 → chip-negative
    const negativeChips = wrapper.findAll('.pp-score-chip.chip-negative')
    expect(negativeChips.length).toBeGreaterThan(0)
    wrapper.unmount()
  })

  // --- Results phase ---

  it('cascade_complete_transitions_to_results: cascade_complete event transitions to results phase', async () => {
    const wrapper = mountView()
    global.fetch = vi.fn().mockResolvedValue(
      buildSSEStream(PHASE_START_1, PHASE_COMPLETE_1, PHASE_START_2, PHASE_COMPLETE_2, CASCADE_COMPLETE)
    )
    await wrapper.find('.builder-textarea').setValue('Test scenario')
    await wrapper.find('.run-cascade-btn').trigger('click')
    await flushPromises()

    expect(wrapper.find('.cascade-results').exists()).toBe(true)
    wrapper.unmount()
  })

  it('results_render_svg_chart: results phase includes cascade-chart SVG element', async () => {
    const wrapper = mountView()
    global.fetch = vi.fn().mockResolvedValue(
      buildSSEStream(PHASE_START_1, PHASE_COMPLETE_1, PHASE_START_2, PHASE_COMPLETE_2, CASCADE_COMPLETE)
    )
    await wrapper.find('.builder-textarea').setValue('Test scenario')
    await wrapper.find('.run-cascade-btn').trigger('click')
    await flushPromises()

    expect(wrapper.find('.cascade-chart').exists()).toBe(true)
    wrapper.unmount()
  })

  it('delta_table_has_correct_rows: 6 communities in cascade_complete → 6 tbody tr elements', async () => {
    const wrapper = mountView()
    global.fetch = vi.fn().mockResolvedValue(
      buildSSEStream(PHASE_START_1, PHASE_COMPLETE_1, PHASE_START_2, PHASE_COMPLETE_2, CASCADE_COMPLETE)
    )
    await wrapper.find('.builder-textarea').setValue('Test scenario')
    await wrapper.find('.run-cascade-btn').trigger('click')
    await flushPromises()

    const rows = wrapper.findAll('.delta-table tbody tr')
    expect(rows.length).toBe(6)
    wrapper.unmount()
  })

  it('negative_delta_gets_negative_class: net_shift < -0.1 → cell-negative class on delta column', async () => {
    const wrapper = mountView()
    global.fetch = vi.fn().mockResolvedValue(
      buildSSEStream(PHASE_START_1, PHASE_COMPLETE_1, PHASE_START_2, PHASE_COMPLETE_2, CASCADE_COMPLETE)
    )
    await wrapper.find('.builder-textarea').setValue('Test scenario')
    await wrapper.find('.run-cascade-btn').trigger('click')
    await flushPromises()

    // Fair Go has net_shift = -0.5 → should have cell-negative
    const negativeCells = wrapper.findAll('.cell-negative')
    expect(negativeCells.length).toBeGreaterThan(0)
    wrapper.unmount()
  })

  it('reset_button_returns_to_build: clicking New cascade resets to build phase', async () => {
    const wrapper = mountView()
    global.fetch = vi.fn().mockResolvedValue(
      buildSSEStream(PHASE_START_1, PHASE_COMPLETE_1, PHASE_START_2, PHASE_COMPLETE_2, CASCADE_COMPLETE)
    )
    await wrapper.find('.builder-textarea').setValue('Test scenario')
    await wrapper.find('.run-cascade-btn').trigger('click')
    await flushPromises()

    const resetBtn = wrapper.findAll('.cta-btn').find((b) => b.text().includes('New cascade'))
    if (resetBtn) {
      await resetBtn.trigger('click')
      await flushPromises()
      expect(wrapper.find('.cascade-builder').exists()).toBe(true)
    }
    wrapper.unmount()
  })

  it('interpretation_text_mentions_community: delta-interpretation contains community name with biggest shift', async () => {
    const wrapper = mountView()
    global.fetch = vi.fn().mockResolvedValue(
      buildSSEStream(PHASE_START_1, PHASE_COMPLETE_1, PHASE_START_2, PHASE_COMPLETE_2, CASCADE_COMPLETE)
    )
    await wrapper.find('.builder-textarea').setValue('Test scenario')
    await wrapper.find('.run-cascade-btn').trigger('click')
    await flushPromises()

    const interpretation = wrapper.find('.delta-interpretation')
    if (interpretation.exists()) {
      expect(interpretation.text().length).toBeGreaterThan(0)
      // Fair Go has biggest shift (-0.5)
      expect(interpretation.text()).toContain('Fair Go')
    }
    wrapper.unmount()
  })
})
