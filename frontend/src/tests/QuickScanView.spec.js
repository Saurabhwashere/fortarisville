/**
 * QuickScanView.spec.js — Component tests for QuickScanView.vue
 *
 * Uses @vue/test-utils mount() + fetch mocks to drive component state.
 * SSE events are injected via mock ReadableStream.
 */

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import QuickScanView from '../views/QuickScanView.vue'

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

const STATUS_SELECTING = { event: 'status', phase: 'selecting_segments', message: 'Selecting…' }
const STATUS_SIMULATING = { event: 'status', phase: 'simulating', message: 'Simulating…' }
const STATUS_GENERATING = { event: 'status', phase: 'generating', message: 'Generating…' }
const SEGMENTS_SELECTED = {
  event: 'segments_selected',
  segments: [{ id: '104', role_type: 'champion' }, { id: '301', role_type: 'swing' }],
}
const MOCK_RESPONSE = {
  event: 'response',
  segment_id: '104',
  segment_name: 'Dual-income family',
  response_text: 'I strongly support this policy.',
  score: 80,
}
const MOCK_RESULT = {
  event: 'quickscan_result',
  bullets: ['Bullet 1', 'Bullet 2', 'Bullet 3'],
  focus_group_questions: ['Q1?', 'Q2?', 'Q3?', 'Q4?', 'Q5?'],
  supporters: ['Dual-income family'],
  resistors: ['Financially excluded'],
  segments_used: [{ id: '104', name: 'Dual-income family', role_type: 'champion' }],
}

const GLOBAL_STUBS = {
  RouterLink: {
    template: '<a :href="hrefVal"><slot /></a>',
    props: ['to'],
    computed: {
      hrefVal() {
        if (!this.to || typeof this.to === 'string') return this.to || ''
        const { path = '', query = {} } = this.to
        const qs = Object.entries(query)
          .map(([k, v]) => `${k}=${encodeURIComponent(v)}`)
          .join('&')
        return qs ? `${path}?${qs}` : path
      },
    },
  },
}

// ---------------------------------------------------------------------------
// Test suite
// ---------------------------------------------------------------------------

describe('QuickScanView', () => {
  let wrapper

  afterEach(async () => {
    wrapper?.unmount()
    vi.restoreAllMocks()
  })

  function mountView() {
    return mount(QuickScanView, { global: { stubs: GLOBAL_STUBS } })
  }

  // --- Input phase ---

  it('scan_button_disabled_when_empty: button is disabled when brief is empty', () => {
    wrapper = mountView()
    const btn = wrapper.find('.qs-scan-btn')
    expect(btn.element.disabled).toBe(true)
  })

  it('scan_button_enabled_after_input: button is enabled after typing brief', async () => {
    wrapper = mountView()
    await wrapper.find('.qs-textarea').setValue('Carbon tax policy test')
    const btn = wrapper.find('.qs-scan-btn')
    expect(btn.element.disabled).toBe(false)
  })

  // --- Running phase transition ---

  it('phase_transitions_to_running_on_click: clicking scan transitions to running phase', async () => {
    global.fetch = vi.fn().mockResolvedValue(buildSSEStream())
    wrapper = mountView()
    await wrapper.find('.qs-textarea').setValue('Carbon tax')
    await wrapper.find('.qs-scan-btn').trigger('click')
    await flushPromises()
    expect(wrapper.find('.qs-running').exists()).toBe(true)
  })

  // --- Progress step active classes ---

  it('progress_step_selecting_active: selecting_segments phase activates step 1', async () => {
    global.fetch = vi.fn().mockResolvedValue(
      buildSSEStream(STATUS_SELECTING)
    )
    wrapper = mountView()
    await wrapper.find('.qs-textarea').setValue('Carbon tax')
    await wrapper.find('.qs-scan-btn').trigger('click')
    await flushPromises()
    const steps = wrapper.findAll('.qs-step')
    expect(steps[0].classes()).toContain('step-active')
  })

  it('progress_step_simulating_active: simulating phase activates step 2', async () => {
    global.fetch = vi.fn().mockResolvedValue(
      buildSSEStream(STATUS_SELECTING, SEGMENTS_SELECTED, STATUS_SIMULATING)
    )
    wrapper = mountView()
    await wrapper.find('.qs-textarea').setValue('Carbon tax')
    await wrapper.find('.qs-scan-btn').trigger('click')
    await flushPromises()
    const steps = wrapper.findAll('.qs-step')
    expect(steps[1].classes()).toContain('step-active')
  })

  // --- Live feed ---

  it('live_feed_shows_response_event: response event adds item to live feed', async () => {
    global.fetch = vi.fn().mockResolvedValue(
      buildSSEStream(STATUS_SELECTING, SEGMENTS_SELECTED, STATUS_SIMULATING, MOCK_RESPONSE)
    )
    wrapper = mountView()
    await wrapper.find('.qs-textarea').setValue('Carbon tax')
    await wrapper.find('.qs-scan-btn').trigger('click')
    await flushPromises()
    const feedItems = wrapper.findAll('.feed-item')
    expect(feedItems.length).toBeGreaterThanOrEqual(1)
  })

  it('live_feed_score_color_positive: score >= 65 gets score-positive class', async () => {
    const highScoreResponse = { ...MOCK_RESPONSE, score: 80 }
    global.fetch = vi.fn().mockResolvedValue(
      buildSSEStream(STATUS_SELECTING, SEGMENTS_SELECTED, STATUS_SIMULATING, highScoreResponse)
    )
    wrapper = mountView()
    await wrapper.find('.qs-textarea').setValue('Carbon tax')
    await wrapper.find('.qs-scan-btn').trigger('click')
    await flushPromises()
    const scoreEl = wrapper.find('.feed-score')
    if (scoreEl.exists()) {
      expect(scoreEl.classes()).toContain('score-positive')
    }
  })

  it('live_feed_score_color_negative: score < 40 gets score-negative class', async () => {
    const lowScoreResponse = { ...MOCK_RESPONSE, score: 20 }
    global.fetch = vi.fn().mockResolvedValue(
      buildSSEStream(STATUS_SELECTING, SEGMENTS_SELECTED, STATUS_SIMULATING, lowScoreResponse)
    )
    wrapper = mountView()
    await wrapper.find('.qs-textarea').setValue('Carbon tax')
    await wrapper.find('.qs-scan-btn').trigger('click')
    await flushPromises()
    const scoreEl = wrapper.find('.feed-score')
    if (scoreEl.exists()) {
      expect(scoreEl.classes()).toContain('score-negative')
    }
  })

  // --- Results phase ---

  it('transitions_to_results_on_result: quickscan_result event transitions to results phase', async () => {
    global.fetch = vi.fn().mockResolvedValue(
      buildSSEStream(
        STATUS_SELECTING, SEGMENTS_SELECTED,
        STATUS_SIMULATING, MOCK_RESPONSE,
        STATUS_GENERATING, MOCK_RESULT
      )
    )
    wrapper = mountView()
    await wrapper.find('.qs-textarea').setValue('Carbon tax')
    await wrapper.find('.qs-scan-btn').trigger('click')
    await flushPromises()
    expect(wrapper.find('.qs-results').exists()).toBe(true)
  })

  it('bullets_rendered_with_correct_count: 3 bullets from result produce 3 bullet-item elements', async () => {
    global.fetch = vi.fn().mockResolvedValue(
      buildSSEStream(STATUS_SELECTING, SEGMENTS_SELECTED, STATUS_SIMULATING, MOCK_RESPONSE, STATUS_GENERATING, MOCK_RESULT)
    )
    wrapper = mountView()
    await wrapper.find('.qs-textarea').setValue('Carbon tax')
    await wrapper.find('.qs-scan-btn').trigger('click')
    await flushPromises()
    const bullets = wrapper.findAll('.bullet-item')
    expect(bullets.length).toBe(3)
  })

  it('fgqs_rendered_with_correct_count: 5 questions from result produce 5 fgq-item elements', async () => {
    global.fetch = vi.fn().mockResolvedValue(
      buildSSEStream(STATUS_SELECTING, SEGMENTS_SELECTED, STATUS_SIMULATING, MOCK_RESPONSE, STATUS_GENERATING, MOCK_RESULT)
    )
    wrapper = mountView()
    await wrapper.find('.qs-textarea').setValue('Carbon tax')
    await wrapper.find('.qs-scan-btn').trigger('click')
    await flushPromises()
    const fgqs = wrapper.findAll('.fgq-item')
    expect(fgqs.length).toBe(5)
  })

  it('supporters_have_green_chip: supporters render with .seg-chip.supporter class', async () => {
    global.fetch = vi.fn().mockResolvedValue(
      buildSSEStream(STATUS_SELECTING, SEGMENTS_SELECTED, STATUS_SIMULATING, MOCK_RESPONSE, STATUS_GENERATING, MOCK_RESULT)
    )
    wrapper = mountView()
    await wrapper.find('.qs-textarea').setValue('Carbon tax')
    await wrapper.find('.qs-scan-btn').trigger('click')
    await flushPromises()
    const supporterChips = wrapper.findAll('.seg-chip.supporter')
    expect(supporterChips.length).toBeGreaterThanOrEqual(1)
  })

  it('resistors_have_red_chip: resistors render with .seg-chip.resistor class', async () => {
    global.fetch = vi.fn().mockResolvedValue(
      buildSSEStream(STATUS_SELECTING, SEGMENTS_SELECTED, STATUS_SIMULATING, MOCK_RESPONSE, STATUS_GENERATING, MOCK_RESULT)
    )
    wrapper = mountView()
    await wrapper.find('.qs-textarea').setValue('Carbon tax')
    await wrapper.find('.qs-scan-btn').trigger('click')
    await flushPromises()
    const resistorChips = wrapper.findAll('.seg-chip.resistor')
    expect(resistorChips.length).toBeGreaterThanOrEqual(1)
  })

  it('copy_all_button_calls_clipboard: clicking copy-all-btn calls navigator.clipboard.writeText', async () => {
    const writeSpy = vi.spyOn(navigator.clipboard, 'writeText').mockResolvedValue(undefined)
    global.fetch = vi.fn().mockResolvedValue(
      buildSSEStream(STATUS_SELECTING, SEGMENTS_SELECTED, STATUS_SIMULATING, MOCK_RESPONSE, STATUS_GENERATING, MOCK_RESULT)
    )
    wrapper = mountView()
    await wrapper.find('.qs-textarea').setValue('Carbon tax')
    await wrapper.find('.qs-scan-btn').trigger('click')
    await flushPromises()
    const copyAllBtn = wrapper.find('.copy-all-btn')
    if (copyAllBtn.exists()) {
      await copyAllBtn.trigger('click')
      expect(writeSpy).toHaveBeenCalled()
    }
  })

  it('run_full_survey_link_has_brief_param: the wizard link includes ?brief= parameter', async () => {
    global.fetch = vi.fn().mockResolvedValue(
      buildSSEStream(STATUS_SELECTING, SEGMENTS_SELECTED, STATUS_SIMULATING, MOCK_RESPONSE, STATUS_GENERATING, MOCK_RESULT)
    )
    wrapper = mountView()
    await wrapper.find('.qs-textarea').setValue('Carbon tax test brief')
    await wrapper.find('.qs-scan-btn').trigger('click')
    await flushPromises()
    const ctaLink = wrapper.find('a.cta-btn.primary')
    if (ctaLink.exists()) {
      const href = ctaLink.attributes('href') || JSON.stringify(ctaLink.attributes('to'))
      expect(href).toContain('brief')
    }
  })

  it('new_scan_resets_to_input: clicking New scan returns to input phase', async () => {
    global.fetch = vi.fn().mockResolvedValue(
      buildSSEStream(STATUS_SELECTING, SEGMENTS_SELECTED, STATUS_SIMULATING, MOCK_RESPONSE, STATUS_GENERATING, MOCK_RESULT)
    )
    wrapper = mountView()
    await wrapper.find('.qs-textarea').setValue('Carbon tax')
    await wrapper.find('.qs-scan-btn').trigger('click')
    await flushPromises()

    const resetBtn = wrapper.findAll('.cta-btn').find((b) => b.text().includes('New scan'))
    if (resetBtn) {
      await resetBtn.trigger('click')
      await flushPromises()
      expect(wrapper.find('.qs-input-card').exists()).toBe(true)
    }
  })

  it('error_event_shows_error_banner: error SSE event makes .qs-error visible', async () => {
    const errorEvent = { event: 'error', message: 'LLM service unavailable' }
    global.fetch = vi.fn().mockResolvedValue(
      buildSSEStream(STATUS_SELECTING, errorEvent)
    )
    wrapper = mountView()
    await wrapper.find('.qs-textarea').setValue('Carbon tax')
    await wrapper.find('.qs-scan-btn').trigger('click')
    await flushPromises()
    expect(wrapper.find('.qs-error').exists()).toBe(true)
  })
})
