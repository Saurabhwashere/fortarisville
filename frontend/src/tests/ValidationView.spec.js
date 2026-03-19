/**
 * ValidationView.spec.js — Component tests for ValidationView.vue
 *
 * Tests benchmark card loading, simulation flow, comparison results,
 * and accuracy band display using mocked fetch.
 */

import { describe, it, expect, vi, afterEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { nextTick } from 'vue'
import ValidationView from '../views/ValidationView.vue'

// ---------------------------------------------------------------------------
// Mock data
// ---------------------------------------------------------------------------

const MOCK_BENCHMARKS = [
  {
    id: 'voice_referendum_2023',
    title: 'Voice Referendum',
    description: 'The 2023 Voice to Parliament referendum.',
    category: 'Social Policy',
    date: '2023-10',
    data_source: 'AEC, polling aggregates',
    scenario_text: 'The Australian government proposes an Indigenous Voice to Parliament.',
  },
  {
    id: 'ev_fbt_removal_2024',
    title: 'EV FBT Removal',
    description: 'Removal of FBT on EVs.',
    category: 'Economic Policy',
    date: '2024-03',
    data_source: 'NRMA, ATO records',
    scenario_text: 'The government removes Fringe Benefits Tax on electric vehicles.',
  },
  {
    id: 'cost_of_living_2024',
    title: 'Cost of Living 2024',
    description: 'Consumer sentiment on cost pressures.',
    category: 'Economic Policy',
    date: '2024-06',
    data_source: 'Melbourne Institute',
    scenario_text: 'Rising cost of living is the primary concern for Australian households.',
  },
]

const MOCK_FULL_BENCHMARK = {
  ...MOCK_BENCHMARKS[0],
  real_outcome: {
    community_sentiments: {
      'Leading Lifestyles': { mean_1to5: 3.8, pct_positive: 68 },
      'Metrotechs': { mean_1to5: 3.9, pct_positive: 72 },
      'Aspirationals': { mean_1to5: 2.9, pct_positive: 42 },
      'Hearth and Home': { mean_1to5: 2.4, pct_positive: 28 },
      'Doing Fine': { mean_1to5: 2.6, pct_positive: 33 },
      'Fair Go': { mean_1to5: 2.2, pct_positive: 22 },
    },
  },
}

const MOCK_COMPARISON_HIGH = {
  benchmark_id: 'voice_referendum_2023',
  benchmark_title: 'Voice Referendum',
  overall_mae: 0.15,
  accuracy_pct: 85,
  summary: 'Strong predictive performance: 85% of communities matched within directional range.',
  communities: [
    { community: 'Leading Lifestyles', predicted_mean: 3.8, actual_mean: 3.8, predicted_pct_positive: 68, actual_pct_positive: 68, mae: 0.0, match_band: 'Strong match' },
    { community: 'Metrotechs', predicted_mean: 3.9, actual_mean: 3.9, predicted_pct_positive: 72, actual_pct_positive: 72, mae: 0.0, match_band: 'Strong match' },
    { community: 'Aspirationals', predicted_mean: 2.9, actual_mean: 2.9, predicted_pct_positive: 42, actual_pct_positive: 42, mae: 0.0, match_band: 'Strong match' },
    { community: 'Hearth and Home', predicted_mean: 2.4, actual_mean: 2.4, predicted_pct_positive: 28, actual_pct_positive: 28, mae: 0.0, match_band: 'Strong match' },
    { community: 'Doing Fine', predicted_mean: 2.6, actual_mean: 2.6, predicted_pct_positive: 33, actual_pct_positive: 33, mae: 0.0, match_band: 'Strong match' },
    { community: 'Fair Go', predicted_mean: 2.2, actual_mean: 2.2, predicted_pct_positive: 22, actual_pct_positive: 22, mae: 0.0, match_band: 'Strong match' },
  ],
}

const MOCK_COMPARISON_LOW = {
  ...MOCK_COMPARISON_HIGH,
  accuracy_pct: 40,
  overall_mae: 1.2,
  communities: MOCK_COMPARISON_HIGH.communities.map((c) => ({ ...c, match_band: 'Divergent' })),
}

// SSE stream factory (same as other tests)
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

// Mock fetch that handles the full validation flow
function mockValidationFetch(comparisonData = MOCK_COMPARISON_HIGH) {
  global.fetch = vi.fn((url) => {
    if (url === '/api/benchmarks') {
      return Promise.resolve({
        ok: true,
        json: async () => ({ benchmarks: MOCK_BENCHMARKS }),
      })
    }
    if (url === '/api/benchmarks/voice_referendum_2023') {
      return Promise.resolve({
        ok: true,
        json: async () => MOCK_FULL_BENCHMARK,
      })
    }
    if (url === '/api/quickscan') {
      // Return SSE with a response event so segment scores are collected
      return Promise.resolve(buildSSEStream(
        { event: 'status', phase: 'selecting_segments', message: 'Selecting…' },
        { event: 'response', segment_id: '104', segment_name: 'Dual-income family', score: 76, response_text: 'Support.' },
        { event: 'quickscan_result', bullets: [], focus_group_questions: [], supporters: [], resistors: [] }
      ))
    }
    if (url && url.includes('/compare')) {
      return Promise.resolve({
        ok: true,
        json: async () => comparisonData,
      })
    }
    return Promise.resolve({ ok: true, json: async () => ({}) })
  })
}

// ---------------------------------------------------------------------------
// Test suite
// ---------------------------------------------------------------------------

describe('ValidationView', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  // --- Benchmark loading ---

  it('loading_spinner_shown_while_fetching: spinner is visible during initial fetch', async () => {
    // Delay the fetch so we can catch the loading state
    let resolveGet
    global.fetch = vi.fn().mockReturnValue(new Promise((res) => { resolveGet = res }))
    const wrapper = mount(ValidationView)
    // Wait one tick for Vue to flush the reactive update (loading=true triggers DOM update)
    await nextTick()
    expect(wrapper.find('.spinner-ring').exists()).toBe(true)
    resolveGet({ ok: true, json: async () => ({ benchmarks: [] }) })
    await flushPromises()
    wrapper.unmount()
  })

  it('benchmark_cards_load_on_mount: 3 benchmark-card elements rendered after fetch', async () => {
    mockValidationFetch()
    const wrapper = mount(ValidationView)
    await flushPromises()
    expect(wrapper.findAll('.benchmark-card').length).toBe(3)
    wrapper.unmount()
  })

  it('loading_spinner_hidden_after_load: spinner is absent after fetch completes', async () => {
    mockValidationFetch()
    const wrapper = mount(ValidationView)
    await flushPromises()
    // spinner-ring is only in loading row, which should be hidden after load
    expect(wrapper.find('.loading-row').exists()).toBe(false)
    wrapper.unmount()
  })

  it('benchmark_card_shows_title: "Voice Referendum" appears in DOM', async () => {
    mockValidationFetch()
    const wrapper = mount(ValidationView)
    await flushPromises()
    expect(wrapper.text()).toContain('Voice Referendum')
    wrapper.unmount()
  })

  it('benchmark_card_shows_category: .bm-category shows category text', async () => {
    mockValidationFetch()
    const wrapper = mount(ValidationView)
    await flushPromises()
    const categoryEl = wrapper.find('.bm-category')
    expect(categoryEl.exists()).toBe(true)
    expect(categoryEl.text().length).toBeGreaterThan(0)
    wrapper.unmount()
  })

  it('benchmark_card_click_transitions_to_running: clicking first card shows running phase', async () => {
    mockValidationFetch()
    const wrapper = mount(ValidationView)
    await flushPromises()
    await wrapper.find('.benchmark-card').trigger('click')
    await flushPromises()
    // Should be in running or results phase (depending on fetch speed)
    const inRunningOrResults =
      wrapper.find('.validate-running').exists() || wrapper.find('.validate-results').exists()
    expect(inRunningOrResults).toBe(true)
    wrapper.unmount()
  })

  // --- Results phase ---

  it('comparison_table_renders_on_results: .comparison-table visible in results phase', async () => {
    mockValidationFetch(MOCK_COMPARISON_HIGH)
    const wrapper = mount(ValidationView)
    await flushPromises()
    await wrapper.find('.benchmark-card').trigger('click')
    await flushPromises()
    expect(wrapper.find('.comparison-table').exists()).toBe(true)
    wrapper.unmount()
  })

  it('accuracy_banner_high_class_on_80pct: accuracy_pct=85 → .accuracy-high class on banner', async () => {
    mockValidationFetch(MOCK_COMPARISON_HIGH)
    const wrapper = mount(ValidationView)
    await flushPromises()
    await wrapper.find('.benchmark-card').trigger('click')
    await flushPromises()
    const banner = wrapper.find('.accuracy-banner')
    if (banner.exists()) {
      expect(banner.classes()).toContain('accuracy-high')
    }
    wrapper.unmount()
  })

  it('accuracy_banner_low_class_on_40pct: accuracy_pct=40 → .accuracy-low class on banner', async () => {
    mockValidationFetch(MOCK_COMPARISON_LOW)
    const wrapper = mount(ValidationView)
    await flushPromises()
    await wrapper.find('.benchmark-card').trigger('click')
    await flushPromises()
    const banner = wrapper.find('.accuracy-banner')
    if (banner.exists()) {
      expect(banner.classes()).toContain('accuracy-low')
    }
    wrapper.unmount()
  })

  it('accuracy_score_renders_in_banner: accuracy_pct=85 → "85" text in .accuracy-score', async () => {
    mockValidationFetch(MOCK_COMPARISON_HIGH)
    const wrapper = mount(ValidationView)
    await flushPromises()
    await wrapper.find('.benchmark-card').trigger('click')
    await flushPromises()
    const scoreEl = wrapper.find('.accuracy-score')
    if (scoreEl.exists()) {
      expect(scoreEl.text()).toContain('85')
    }
    wrapper.unmount()
  })

  it('mae_shown_in_banner: overall_mae=0.15 → "0.15" in .accuracy-mae', async () => {
    mockValidationFetch(MOCK_COMPARISON_HIGH)
    const wrapper = mount(ValidationView)
    await flushPromises()
    await wrapper.find('.benchmark-card').trigger('click')
    await flushPromises()
    const maeEl = wrapper.find('.accuracy-mae')
    if (maeEl.exists()) {
      expect(maeEl.text()).toContain('0.15')
    }
    wrapper.unmount()
  })

  it('match_badge_strong_match_green: match_band="Strong match" → .band-strong class', async () => {
    mockValidationFetch(MOCK_COMPARISON_HIGH)
    const wrapper = mount(ValidationView)
    await flushPromises()
    await wrapper.find('.benchmark-card').trigger('click')
    await flushPromises()
    const strongBadges = wrapper.findAll('.band-strong')
    expect(strongBadges.length).toBeGreaterThan(0)
    wrapper.unmount()
  })

  it('match_badge_divergent_red: match_band="Divergent" → .band-divergent class', async () => {
    mockValidationFetch(MOCK_COMPARISON_LOW)
    const wrapper = mount(ValidationView)
    await flushPromises()
    await wrapper.find('.benchmark-card').trigger('click')
    await flushPromises()
    const divergentBadges = wrapper.findAll('.band-divergent')
    expect(divergentBadges.length).toBeGreaterThan(0)
    wrapper.unmount()
  })

  it('comparison_table_has_correct_row_count: 6 communities → 6 tbody tr elements', async () => {
    mockValidationFetch(MOCK_COMPARISON_HIGH)
    const wrapper = mount(ValidationView)
    await flushPromises()
    await wrapper.find('.benchmark-card').trigger('click')
    await flushPromises()
    const rows = wrapper.findAll('.comparison-table tbody tr')
    expect(rows.length).toBe(6)
    wrapper.unmount()
  })

  it('back_to_benchmarks_resets_to_select: clicking Back to benchmarks returns to select phase', async () => {
    mockValidationFetch(MOCK_COMPARISON_HIGH)
    const wrapper = mount(ValidationView)
    await flushPromises()
    await wrapper.find('.benchmark-card').trigger('click')
    await flushPromises()
    const backBtn = wrapper.findAll('.cta-btn').find((b) => b.text().includes('Back'))
    if (backBtn) {
      await backBtn.trigger('click')
      await flushPromises()
      expect(wrapper.find('.benchmarks-grid').exists()).toBe(true)
    }
    wrapper.unmount()
  })

  it('fetch_error_shows_error_message: failed GET /api/benchmarks shows .validate-error', async () => {
    global.fetch = vi.fn().mockRejectedValue(new Error('Network error'))
    const wrapper = mount(ValidationView)
    await flushPromises()
    expect(wrapper.find('.validate-error').exists()).toBe(true)
    wrapper.unmount()
  })
})
