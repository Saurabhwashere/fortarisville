<template>
  <div class="social-view">
    <div class="social-header">
      <router-link to="/" class="back-link">← Back</router-link>
      <h1 class="social-title">Decision Test</h1>
      <p class="social-subtitle">
        Full simulation across 5 role segments — see how your workforce reacts before you announce anything
      </p>
    </div>

    <!-- Demo scenarios -->
    <div class="demo-section">
      <div class="demo-label">Try a demo hypothesis</div>
      <div class="demo-cards">
        <button
          v-for="demo in DEMOS"
          :key="demo.name"
          class="demo-card"
          type="button"
          @click="loadDemo(demo)"
        >
          <span class="demo-card-icon">{{ demo.icon }}</span>
          <span class="demo-card-name">{{ demo.name }}</span>
          <span class="demo-card-hint">{{ demo.hint }}</span>
        </button>
      </div>
    </div>

    <div class="form-card">
      <h2 class="form-heading">New Decision Test</h2>

      <form class="project-form" @submit.prevent="handleSubmit" novalidate>
        <!-- Project name -->
        <div class="field">
          <label class="field-label" for="project-name">Project Name</label>
          <input
            id="project-name"
            v-model="formData.name"
            type="text"
            class="field-input"
            placeholder="e.g. Housing Affordability Q1 2026"
            required
            :disabled="loading"
          />
        </div>

        <!-- Scenario text -->
        <div class="field">
          <label class="field-label" for="scenario-text">
            Scenario
            <span class="field-hint">Paste or describe the scenario to simulate</span>
          </label>
          <textarea
            id="scenario-text"
            v-model="formData.seedText"
            class="field-textarea"
            placeholder="Describe the decision or policy change you're considering. Include the 'what', the 'why', and how it will affect different levels of the organization. The more context you provide, the richer the simulation."
            rows="8"
            required
            :disabled="loading"
          ></textarea>
        </div>

        <!-- Population size + rounds row -->
        <div class="field-row">
          <div class="field field-narrow">
            <label class="field-label" for="population-size">
              Population Size
              <span class="field-hint">Synthetic agents (10 – 2000)</span>
            </label>
            <input
              id="population-size"
              v-model.number="formData.populationSize"
              type="number"
              class="field-input"
              min="10"
              max="2000"
              step="10"
              required
              :disabled="loading"
            />
          </div>

          <div class="field field-narrow">
            <label class="field-label" for="rounds">
              Simulation Rounds
              <span class="field-hint">Interaction cycles (1 – 20)</span>
            </label>
            <input
              id="rounds"
              v-model.number="formData.rounds"
              type="number"
              class="field-input"
              min="1"
              max="20"
              step="1"
              required
              :disabled="loading"
            />
          </div>
        </div>

        <!-- Validation error -->
        <p v-if="validationError" class="form-error">{{ validationError }}</p>

        <!-- API error -->
        <div v-if="apiError" class="error-block">
          <strong>Error:</strong> {{ apiError }}
        </div>

        <!-- Submit button -->
        <button type="submit" class="submit-btn" :disabled="loading">
          <span v-if="loading" class="btn-loading">
            <span class="spinner"></span>
            Building knowledge graph…
          </span>
          <span v-else>Create Project &amp; Build Graph</span>
        </button>
      </form>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { createProject } from '../services/api.js'

const router = useRouter()

const DEMOS = [
  {
    icon: '📅',
    name: '4-Day Work Week',
    hint: 'Compressed schedule, same pay',
    projectName: '4-Day Work Week Proposal',
    seedText: `We are considering moving to a 4-day work week (Monday–Thursday, 32 hours) with no reduction in pay. Fridays would become optional — employees can work if they need to, but are not expected to. The goal is to improve wellbeing, reduce burnout, and attract talent in a competitive market.\n\nAll client-facing commitments will be honoured through better scheduling and reduced internal meetings. Managers will be empowered to decide how their teams implement the change. The pilot would run for 3 months before a formal review.\n\nHow will employees across different levels and roles respond to this change? Where will we face resistance, and what concerns should we address before the announcement?`,
  },
  {
    icon: '🏠',
    name: 'Return to Office',
    hint: '3 days in-office mandate',
    projectName: 'Return-to-Office Policy',
    seedText: `We are planning to introduce a mandatory 3-day in-office policy starting next quarter. Employees will be expected to be in the office Tuesday, Wednesday, and Thursday each week. Mondays and Fridays remain flexible.\n\nThe rationale is to strengthen collaboration, onboard new hires faster, and rebuild company culture that has weakened since remote work became the default. Desks will be allocated on a hotdesk basis and we are upgrading office facilities.\n\nHow will different employee groups react to this mandate? Which segments are most at risk of attrition, and what messaging will be most effective for each group?`,
  },
  {
    icon: '💸',
    name: 'Pay Freeze',
    hint: 'No salary increases this cycle',
    projectName: 'Salary Freeze Communication',
    seedText: `Due to macroeconomic headwinds and a need to preserve runway, we are planning to freeze base salaries for the next 12 months. No merit increases, cost-of-living adjustments, or promotions with pay changes will occur during this period.\n\nBonuses remain intact for high performers, and equity grants are still available for senior staff. The executive team will also freeze their own compensation. Leadership wants to be transparent about the decision and communicate it proactively rather than waiting for the annual review cycle.\n\nHow will employees across different levels respond to this news? What are the highest-risk groups for disengagement or attrition, and what supporting actions would reduce negative impact?`,
  },
  {
    icon: '🤖',
    name: 'AI Tool Rollout',
    hint: 'Company-wide AI assistant mandate',
    projectName: 'AI Tools Adoption',
    seedText: `We are rolling out an AI-assisted workflow platform across the entire company. All employees will be expected to use it for drafting, summarising, and routine task automation. Training will be provided, and productivity benchmarks will be set in partnership with each team.\n\nThe intent is to increase output capacity without increasing headcount. Some repetitive roles may be restructured as a result. Leadership believes this will free employees to focus on higher-value work, but we recognise there may be anxiety about job security.\n\nHow will different employee segments respond to the rollout and the implicit message about headcount? What communication strategy will reduce fear and drive genuine adoption?`,
  },
]

const formData = reactive({
  name: '',
  seedText: '',
  populationSize: 500,
  rounds: 10,
})

function loadDemo(demo) {
  formData.name = demo.projectName
  formData.seedText = demo.seedText
}

const loading = ref(false)
const validationError = ref('')
const apiError = ref('')

function validate() {
  if (!formData.name.trim()) return 'Project name is required.'
  if (!formData.seedText.trim()) return 'Scenario text is required.'
  if (formData.populationSize < 10 || formData.populationSize > 2000) {
    return 'Population size must be between 10 and 2000.'
  }
  if (formData.rounds < 1 || formData.rounds > 20) {
    return 'Rounds must be between 1 and 20.'
  }
  return ''
}

async function handleSubmit() {
  validationError.value = ''
  apiError.value = ''

  const err = validate()
  if (err) {
    validationError.value = err
    return
  }

  loading.value = true
  try {
    const project = await createProject(
      formData.name.trim(),
      formData.seedText.trim(),
      formData.populationSize,
      formData.rounds,
    )
    router.push({ name: 'project', params: { id: project.id } })
  } catch (e) {
    apiError.value = e.message || 'Failed to create project. Please try again.'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.social-view {
  max-width: 780px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 2rem;
}

.back-link {
  display: inline-block;
  font-size: 0.875rem;
  color: var(--text3);
  text-decoration: none;
  margin-bottom: 0.5rem;
  transition: color 0.15s;
}

.back-link:hover {
  color: var(--accent);
}

.social-header {
  padding: 0.5rem 0 0;
}

.social-title {
  font-size: 2rem;
  font-weight: 700;
  color: var(--text);
  letter-spacing: -0.02em;
  margin-bottom: 0.5rem;
}

.social-subtitle {
  color: var(--text3);
  font-size: 0.9375rem;
}

/* Demo scenarios */
.demo-section {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.demo-label {
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--text3);
  text-transform: uppercase;
  letter-spacing: 0.06em;
}

.demo-cards {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 0.75rem;
}

.demo-card {
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: var(--radius);
  padding: 0.875rem 1rem;
  cursor: pointer;
  text-align: left;
  transition: border-color 0.15s, box-shadow 0.15s, transform 0.1s;
  font-family: inherit;
}

.demo-card:hover {
  border-color: var(--accent);
  box-shadow: 0 0 0 2px rgba(232, 93, 38, 0.1);
  transform: translateY(-1px);
}

.demo-card-icon {
  font-size: 1.25rem;
  line-height: 1;
}

.demo-card-name {
  font-size: 0.875rem;
  font-weight: 600;
  color: var(--text);
}

.demo-card-hint {
  font-size: 0.78rem;
  color: var(--text3);
}

@media (max-width: 700px) {
  .demo-cards {
    grid-template-columns: repeat(2, 1fr);
  }
}

@media (max-width: 420px) {
  .demo-cards {
    grid-template-columns: 1fr;
  }
}

/* Card */
.form-card {
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 2rem 2rem 2.5rem;
}

.form-heading {
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--text3);
  margin-bottom: 1.75rem;
  padding-bottom: 0.75rem;
  border-bottom: 0.5px solid var(--border);
  text-transform: uppercase;
  letter-spacing: 0.06em;
}

/* Form layout */
.project-form {
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
}

.field-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 1.5rem;
}

.field-narrow {
  min-width: 0;
}

.field-label {
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--text2);
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.field-hint {
  font-weight: 400;
  color: var(--text3);
  font-size: 0.78rem;
  text-transform: none;
  letter-spacing: 0;
}

.field-input,
.field-textarea {
  background: var(--surface);
  border: 0.5px solid var(--border2);
  border-radius: var(--radius);
  padding: 0.625rem 0.875rem;
  font-size: 0.9375rem;
  color: var(--text);
  font-family: inherit;
  transition: border-color 0.15s, box-shadow 0.15s;
  width: 100%;
}

.field-input:focus,
.field-textarea:focus {
  outline: none;
  border-color: var(--accent);
  box-shadow: 0 0 0 3px rgba(232, 93, 38, 0.12);
}

.field-input:disabled,
.field-textarea:disabled {
  background: var(--bg2);
  color: var(--text3);
  cursor: not-allowed;
}

.field-textarea {
  resize: vertical;
  min-height: 160px;
  line-height: 1.6;
}

/* Errors */
.form-error {
  color: var(--red);
  font-size: 0.875rem;
  padding: 0.5rem 0.75rem;
  background: var(--red-bg);
  border-left: 3px solid var(--red);
  border-radius: 3px;
}

.error-block {
  background: var(--red-bg);
  border: 0.5px solid #e8b4b4;
  border-radius: var(--radius);
  padding: 0.875rem 1rem;
  color: var(--red);
  font-size: 0.9rem;
}

/* Submit */
.submit-btn {
  align-self: flex-start;
  background: var(--accent);
  color: #ffffff;
  border: none;
  border-radius: var(--radius);
  padding: 0.75rem 1.75rem;
  font-size: 0.9375rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s, transform 0.1s;
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  font-family: inherit;
}

.submit-btn:hover:not(:disabled) {
  background: var(--accent2);
  transform: translateY(-1px);
}

.submit-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
  transform: none;
}

.btn-loading {
  display: inline-flex;
  align-items: center;
  gap: 0.6rem;
}

/* Spinner */
.spinner {
  width: 14px;
  height: 14px;
  border: 2px solid rgba(255, 255, 255, 0.4);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 0.7s linear infinite;
  flex-shrink: 0;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

@media (max-width: 600px) {
  .field-row {
    grid-template-columns: 1fr;
  }

  .form-card {
    padding: 1.25rem 1rem 1.75rem;
  }
}
</style>
