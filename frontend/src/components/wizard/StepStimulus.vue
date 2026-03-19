<template>
  <div class="screen">
    <div class="screen-header">
      <h1 class="page-title">Define your stimulus</h1>
      <p class="page-sub">Describe the product, policy, or concept you want to test with Australian consumers.</p>
    </div>

    <div class="card">
      <!-- Category + Geography row -->
      <div class="two-col">
        <div>
          <label class="label">Category</label>
          <select v-model="category" class="field-select">
            <option value="">Select a category…</option>
            <option>Consumer Product</option>
            <option>Policy / Regulation</option>
            <option>Employer Brand / Workplace</option>
            <option>FMCG</option>
            <option>Financial Services</option>
            <option>Pricing / Fee Change</option>
            <option>Communications / Messaging</option>
            <option>Other</option>
          </select>
        </div>
        <div>
          <label class="label">Geography</label>
          <select v-model="geography" class="field-select">
            <option value="">Select geography…</option>
            <option>Australia-wide</option>
            <option>Sydney metro</option>
            <option>Melbourne metro</option>
            <option>Brisbane metro</option>
            <option>Regional Australia</option>
            <option>Other</option>
          </select>
        </div>
      </div>

      <!-- Concept textarea -->
      <label class="label" style="margin-top: 1.25rem;">Concept</label>
      <textarea
        ref="conceptRef"
        v-model="concept"
        class="field-textarea concept-textarea"
        placeholder="Describe the concept in plain language. Include who it affects, what it costs or provides, and any key details a consumer would want to know…"
        @input="autoGrow"
      ></textarea>

      <!-- Research questions -->
      <div class="questions-section">
        <label class="label" style="margin-top: 1.25rem;">Research Questions</label>

        <div v-if="!questions.length" class="q-empty">No questions added yet — the AI will ask about overall intent by default.</div>

        <div v-for="(q, i) in questions" :key="q.id" class="q-item">
          <span class="q-type-tag">{{ q.type }}</span>
          <template v-if="q.editing">
            <input
              :ref="el => { if (el) editInputRefs[q.id] = el }"
              v-model="q.editText"
              class="q-edit-input"
              @keydown.enter.prevent="saveEdit(q)"
              @keydown.escape.prevent="cancelEdit(q)"
              @blur="saveEdit(q)"
            />
          </template>
          <template v-else>
            <span class="q-text q-text-editable" @click="startEdit(q)">{{ q.text }}</span>
          </template>
          <button class="q-del" @click="deleteQuestion(i)" title="Remove">×</button>
        </div>

        <!-- Add question row -->
        <div class="add-row">
          <input
            v-model="newQText"
            class="new-q-input"
            placeholder="Add a research question…"
            @keydown.enter.prevent="addQuestion"
          />
          <select v-model="newQType" class="new-q-type">
            <option>Purchase intent</option>
            <option>Open response</option>
            <option>Barrier</option>
            <option>Recommendation</option>
            <option>Emotion</option>
            <option>Awareness</option>
            <option>Other</option>
          </select>
          <button class="btn-add" @click="addQuestion" :disabled="!newQText.trim()">+ Add</button>
        </div>
      </div>

      <!-- Respondents per segment -->
      <div style="margin-top: 1.5rem;">
        <label class="label">Respondents per segment</label>
        <div class="resp-options">
          <button
            v-for="opt in respondentOptions"
            :key="opt.n"
            class="resp-opt"
            :class="{ sel: respondentsPerSegment === opt.n }"
            @click="respondentsPerSegment = opt.n"
          >
            <div class="ro-n">{{ opt.n }}</div>
            <div class="ro-label">{{ opt.label }}</div>
            <div class="ro-time">{{ opt.time }}</div>
          </button>
          <button
            class="resp-opt resp-opt-custom"
            :class="{ sel: isCustom }"
            @click="isCustom = true"
          >
            <input
              v-if="isCustom"
              v-model.number="customN"
              class="ro-custom-input"
              type="number"
              min="1"
              max="50"
              @click.stop
              @input="respondentsPerSegment = customN"
            />
            <div v-else class="ro-n">?</div>
            <div class="ro-label">Custom</div>
          </button>
        </div>
        <div class="input-hint">
          {{ questions.length || 1 }} question{{ (questions.length || 1) !== 1 ? 's' : '' }} × {{ respondentsPerSegment }} respondents = {{ (questions.length || 1) * respondentsPerSegment }} responses per segment
        </div>
      </div>

      <!-- CTA -->
      <div class="btn-row" style="margin-top: 2rem;">
        <div></div>
        <button
          class="btn btn-accent"
          :disabled="!concept.trim()"
          @click="handleNext"
        >
          Choose segments →
        </button>
      </div>
    </div>

    <!-- Undo toast -->
    <div v-if="undoToast" class="undo-toast">
      Question removed
      <button class="undo-btn" @click="undoDelete">Undo</button>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, nextTick } from 'vue'

const props = defineProps({
  initialData: { type: Object, default: null },
})

const emit = defineEmits(['next'])

// Form state
const category = ref(props.initialData?.category || '')
const geography = ref(props.initialData?.geography || '')
const concept = ref(props.initialData?.stimulus || '')
const respondentsPerSegment = ref(props.initialData?.respondentsPerSegment || 5)
const isCustom = ref(false)
const customN = ref(5)

const questions = reactive(
  (props.initialData?.questions || []).map((q, i) => ({
    id: i,
    text: typeof q === 'string' ? q : q.text,
    type: typeof q === 'string' ? 'Open response' : (q.type || 'Open response'),
    editing: false,
    editText: '',
  }))
)

let nextId = questions.length

const newQText = ref('')
const newQType = ref('Purchase intent')
const editInputRefs = {}

const respondentOptions = [
  { n: 3,  label: 'Quick',    time: '~2 min' },
  { n: 5,  label: 'Standard', time: '~4 min' },
  { n: 10, label: 'Robust',   time: '~8 min' },
  { n: 20, label: 'Deep',     time: '~16 min' },
]

// Auto-grow textarea
const conceptRef = ref(null)
function autoGrow() {
  const el = conceptRef.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = el.scrollHeight + 'px'
}

// Question management
function addQuestion() {
  if (!newQText.value.trim()) return
  questions.push({
    id: nextId++,
    text: newQText.value.trim(),
    type: newQType.value,
    editing: false,
    editText: '',
  })
  newQText.value = ''
}

function startEdit(q) {
  q.editText = q.text
  q.editing = true
  nextTick(() => {
    const el = editInputRefs[q.id]
    if (el) el.focus()
  })
}

function saveEdit(q) {
  if (q.editText.trim()) q.text = q.editText.trim()
  q.editing = false
}

function cancelEdit(q) {
  q.editing = false
}

// Delete with undo
let deletedQ = null
let deletedIndex = -1
const undoToast = ref(false)
let undoTimer = null

function deleteQuestion(i) {
  deletedQ = { ...questions[i] }
  deletedIndex = i
  questions.splice(i, 1)
  undoToast.value = true
  if (undoTimer) clearTimeout(undoTimer)
  undoTimer = setTimeout(() => {
    undoToast.value = false
    deletedQ = null
  }, 3000)
}

function undoDelete() {
  if (deletedQ !== null) {
    questions.splice(deletedIndex, 0, deletedQ)
    deletedQ = null
    undoToast.value = false
    if (undoTimer) clearTimeout(undoTimer)
  }
}

function handleNext() {
  if (!concept.value.trim()) return
  emit('next', {
    stimulus: concept.value.trim(),
    category: category.value,
    geography: geography.value,
    questions: questions.map(q => ({ text: q.text, type: q.type })),
    respondentsPerSegment: respondentsPerSegment.value,
  })
}
</script>

<style scoped>
.screen {
  display: flex;
  flex-direction: column;
  gap: 0;
  animation: fadeUp 0.2s ease;
}

@keyframes fadeUp {
  from { opacity: 0; transform: translateY(5px); }
  to   { opacity: 1; transform: none; }
}

.screen-header {
  margin-bottom: 1.5rem;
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

.card {
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 1.5rem 1.75rem;
  margin-bottom: 1.25rem;
}

.label {
  font-size: 0.75rem;
  font-weight: 500;
  color: var(--text2);
  letter-spacing: 0.04em;
  text-transform: uppercase;
  display: block;
  margin-bottom: 8px;
}

.two-col {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

.field-select {
  width: 100%;
  padding: 11px 14px;
  font-size: 0.9375rem;
  font-family: inherit;
  border: 0.5px solid var(--border2);
  border-radius: var(--radius);
  background: var(--surface);
  color: var(--text);
  cursor: pointer;
  transition: border-color 0.15s;
}

.field-select:focus {
  outline: none;
  border-color: var(--accent);
}

.field-textarea {
  width: 100%;
  padding: 12px 14px;
  font-size: 0.9375rem;
  font-family: inherit;
  border: 0.5px solid var(--border2);
  border-radius: var(--radius);
  background: var(--surface);
  color: var(--text);
  resize: none;
  transition: border-color 0.15s;
  min-height: 80px;
  overflow: hidden;
  line-height: 1.6;
}

.field-textarea:focus {
  outline: none;
  border-color: var(--accent);
}

/* Questions */
.questions-section {
  margin-top: 0.25rem;
}

.q-empty {
  font-size: 0.875rem;
  color: var(--text3);
  padding: 12px 0 8px;
  font-style: italic;
}

.q-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 14px;
  background: var(--bg2);
  border-radius: var(--radius);
  margin-bottom: 8px;
  font-size: 0.9375rem;
}

.q-type-tag {
  font-size: 0.6875rem;
  font-weight: 500;
  padding: 3px 10px;
  border-radius: 10px;
  background: var(--accent-bg);
  color: var(--accent);
  border: 0.5px solid var(--accent-bd);
  white-space: nowrap;
  flex-shrink: 0;
}

.q-text {
  flex: 1;
  color: var(--text);
}

.q-text-editable {
  cursor: text;
  transition: color 0.1s;
}

.q-text-editable:hover {
  color: var(--accent2);
  text-decoration: underline;
  text-decoration-style: dotted;
  text-decoration-color: var(--accent2);
}

.q-edit-input {
  flex: 1;
  padding: 4px 10px;
  font-size: 0.9375rem;
  border: 0.5px solid var(--accent);
  border-radius: 6px;
  background: var(--surface);
  font-family: inherit;
  color: var(--text);
}

.q-del {
  color: var(--text3);
  cursor: pointer;
  font-size: 1.125rem;
  line-height: 1;
  padding: 0 2px;
  background: none;
  border: none;
  flex-shrink: 0;
}

.q-del:hover { color: var(--red); }

/* Add row */
.add-row {
  display: flex;
  gap: 8px;
  margin-top: 8px;
}

.new-q-input {
  flex: 1;
  padding: 9px 14px;
  font-size: 0.9375rem;
  border: 0.5px solid var(--border2);
  border-radius: var(--radius);
  background: var(--surface);
  color: var(--text);
  font-family: inherit;
  transition: border-color 0.15s;
}

.new-q-input:focus {
  outline: none;
  border-color: var(--accent);
}

.new-q-type {
  padding: 9px 12px;
  font-size: 0.8125rem;
  border: 0.5px solid var(--border2);
  border-radius: var(--radius);
  background: var(--surface);
  color: var(--text);
  cursor: pointer;
  font-family: inherit;
}

.btn-add {
  padding: 9px 16px;
  border-radius: var(--radius);
  font-size: 0.875rem;
  font-family: inherit;
  cursor: pointer;
  font-weight: 500;
  border: 0.5px solid var(--border2);
  background: var(--surface);
  color: var(--text2);
  white-space: nowrap;
  transition: all 0.15s;
}

.btn-add:not(:disabled):hover {
  border-color: var(--accent-bd);
  color: var(--accent);
  background: var(--accent-bg);
}

.btn-add:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

/* Respondents */
.resp-options {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.resp-opt {
  flex: 1;
  min-width: 100px;
  padding: 14px 16px;
  border: 0.5px solid var(--border2);
  border-radius: var(--radius);
  cursor: pointer;
  text-align: center;
  transition: all 0.15s;
  background: var(--surface);
  font-family: inherit;
}

.resp-opt:hover {
  background: var(--bg2);
}

.resp-opt.sel {
  border-color: var(--accent);
  background: var(--accent-bg);
}

.ro-n {
  font-family: 'Instrument Serif', serif;
  font-style: italic;
  font-size: 1.625rem;
  color: var(--text);
  line-height: 1.1;
}

.resp-opt.sel .ro-n { color: var(--accent); }

.ro-label {
  font-size: 0.8125rem;
  color: var(--text3);
  margin-top: 3px;
}

.resp-opt.sel .ro-label { color: var(--accent2); }

.ro-time {
  font-size: 0.6875rem;
  color: var(--text3);
  margin-top: 2px;
  font-family: 'DM Mono', monospace;
}

.resp-opt-custom {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}

.ro-custom-input {
  width: 56px;
  padding: 4px 6px;
  font-size: 1.25rem;
  text-align: center;
  font-family: 'Instrument Serif', serif;
  font-style: italic;
  color: var(--text);
  border: 0.5px solid var(--border2);
  border-radius: 8px;
  background: transparent;
  outline: none;
}

.resp-opt-custom.sel .ro-custom-input {
  border-color: var(--accent);
  color: var(--accent);
}

input[type=number]::-webkit-inner-spin-button,
input[type=number]::-webkit-outer-spin-button {
  -webkit-appearance: none;
}

.input-hint {
  font-size: 0.8125rem;
  color: var(--text3);
  margin-top: 8px;
}

/* Buttons */
.btn-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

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

/* Undo toast */
.undo-toast {
  position: fixed;
  bottom: 24px;
  right: 24px;
  background: var(--text);
  color: var(--surface);
  padding: 10px 18px;
  border-radius: var(--radius);
  font-size: 0.875rem;
  z-index: 200;
  display: flex;
  align-items: center;
  gap: 10px;
  animation: toastIn 0.2s ease;
}

@keyframes toastIn {
  from { opacity: 0; transform: translateY(8px); }
  to   { opacity: 1; transform: none; }
}

.undo-btn {
  background: none;
  border: none;
  color: var(--accent-bg);
  font-size: 0.875rem;
  font-weight: 500;
  cursor: pointer;
  padding: 0;
  font-family: inherit;
  text-decoration: underline;
}

.undo-btn:hover { color: #fff; }

@media (max-width: 600px) {
  .two-col {
    grid-template-columns: 1fr;
  }

  .add-row {
    flex-wrap: wrap;
  }

  .add-row .new-q-type {
    flex: 1 1 100%;
  }
}
</style>
