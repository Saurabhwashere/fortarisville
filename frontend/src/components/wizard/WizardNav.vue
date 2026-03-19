<template>
  <div class="step-pill-bar">
    <div class="step-pill">
      <span v-for="(label, i) in steps" :key="i" class="step-pill-item">
        <span v-if="i > 0" class="step-divider" />
        <button
          class="step"
          :class="{ active: step === i, done: step > i }"
          :disabled="step < i"
          @click="step > i && emit('go-to', i)"
        >
          <span class="step-num">{{ step > i ? '✓' : i + 1 }}</span>
          {{ label }}
        </button>
      </span>
    </div>
  </div>
</template>

<script setup>
defineProps({
  step: { type: Number, required: true },
  steps: { type: Array, required: true },
})

const emit = defineEmits(['go-to'])
</script>

<style scoped>
.step-pill-bar {
  position: sticky;
  top: 56px;
  z-index: 90;
  display: flex;
  justify-content: center;
  padding: 14px 2rem 10px;
  background: var(--bg);
}

.step-pill {
  display: inline-flex;
  align-items: center;
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: 100px;
  box-shadow: var(--shadow);
  padding: 0 4px;
  overflow: hidden;
}

.step-pill-item {
  display: flex;
  align-items: center;
}

.step-divider {
  display: inline-block;
  width: 0.5px;
  height: 16px;
  background: var(--border);
  flex-shrink: 0;
}

.step {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0.625rem 1.25rem;
  border: none;
  background: none;
  border-radius: 100px;
  font-size: 0.875rem;
  font-weight: 500;
  color: var(--text3);
  cursor: default;
  transition: background 0.15s, color 0.15s;
  font-family: inherit;
  white-space: nowrap;
  user-select: none;
}

.step:hover {
  color: var(--text2);
}

.step.active {
  color: var(--text);
  background: var(--bg2);
}

.step.done {
  color: var(--text2);
  cursor: pointer;
}

.step-num {
  width: 22px;
  height: 22px;
  border-radius: 50%;
  border: 0.5px solid var(--border2);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  font-weight: 500;
  flex-shrink: 0;
}

.step.active .step-num {
  background: var(--accent);
  border-color: var(--accent);
  color: #fff;
}

.step.done .step-num {
  background: var(--green);
  border-color: var(--green);
  color: #fff;
}
</style>
