<template>
  <div class="wizard-shell">
    <WizardNav :step="step" :steps="STEPS" @go-to="goTo" />

    <div class="wizard-content">
      <!-- Step 0 — Stimulus -->
      <StepStimulus
        v-if="step === 0"
        :initial-data="stimulusData"
        @next="onStimulusDone"
      />

      <!-- Step 1 — Segments -->
      <StepSegments
        v-else-if="step === 1"
        :stimulus-data="stimulusData"
        :initial-selected-ids="segmentData.selectedIds"
        :initial-segment-roles="segmentData.segmentRoles"
        @next="onSegmentsDone"
        @back="goTo(0)"
      />

      <!-- Step 2 — Running -->
      <StepRunning
        v-else-if="step === 2"
        :stimulus-data="stimulusData"
        :selected-ids="segmentData.selectedIds"
        :segment-roles="segmentData.segmentRoles"
        :respondents-per-segment="stimulusData.respondentsPerSegment"
        @done="onSimulationDone"
        @stop="goTo(1)"
      />

      <!-- Step 3 — Results -->
      <StepResults
        v-else-if="step === 3"
        :report="report"
        @new-simulation="resetAll"
        @test-framing="testDifferentFraming"
        @add-segments="addMoreSegments"
        @deepen="deepenSegment"
      />
    </div>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import WizardNav from '../components/wizard/WizardNav.vue'
import StepStimulus from '../components/wizard/StepStimulus.vue'
import StepSegments from '../components/wizard/StepSegments.vue'
import StepRunning from '../components/wizard/StepRunning.vue'
import StepResults from '../components/wizard/StepResults.vue'

const STEPS = ['Stimulus', 'Segments', 'Simulation', 'Results']

const step = ref(0)
function goTo(n) { step.value = n }

// Step 0 state
const stimulusData = reactive({
  stimulus: '',
  category: '',
  geography: '',
  questions: [],
  respondentsPerSegment: 5,
})

// Step 1 state
const segmentData = reactive({
  selectedIds: null,    // Set or null
  segmentRoles: {},
})

// Step 3 state
const report = ref(null)

// Step 0 → 1
function onStimulusDone(data) {
  Object.assign(stimulusData, data)
  step.value = 1
}

// Step 1 → 2
function onSegmentsDone(data) {
  segmentData.selectedIds = data.selectedIds
  segmentData.segmentRoles = data.segmentRoles
  step.value = 2
}

// Step 2 → 3
function onSimulationDone(reportData) {
  report.value = reportData
  step.value = 3
}

// Follow-up actions
function resetAll() {
  stimulusData.stimulus = ''
  stimulusData.category = ''
  stimulusData.geography = ''
  stimulusData.questions = []
  stimulusData.respondentsPerSegment = 5
  segmentData.selectedIds = null
  segmentData.segmentRoles = {}
  report.value = null
  step.value = 0
}

function testDifferentFraming() {
  // Keep all settings, just go back to stimulus
  report.value = null
  step.value = 0
}

function addMoreSegments() {
  // Keep stimulus, go back to segment selection
  report.value = null
  step.value = 1
}

function deepenSegment() {
  // Increase respondents to 20, restart from step 0
  stimulusData.respondentsPerSegment = 20
  report.value = null
  step.value = 0
}
</script>

<style scoped>
.wizard-shell {
  max-width: 900px;
  margin: 0 auto;
}

.wizard-content {
  padding: 0 0 3rem;
}
</style>
