<template>
  <div
    class="seg-card"
    :class="{
      sel: selected,
      'ai-rec': aiRecommended && !selected,
    }"
    @click="emit('toggle')"
  >
    <div class="sc-header">
      <div class="sc-check" :class="{ checked: selected }">
        <span v-if="selected">✓</span>
      </div>
      <span v-if="roleBadge" class="sc-role" :class="roleBadge.cls">{{ roleBadge.label }}</span>
    </div>
    <div class="sc-name">{{ segment.name }}</div>
    <div class="sc-inc">{{ segment.income }}</div>
    <div class="sc-tags">
      <span v-for="tag in segment.tags" :key="tag" class="sc-tag">{{ tag }}</span>
    </div>
    <div v-if="segment.reason" class="sc-reason">{{ segment.reason }}</div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  segment: { type: Object, required: true },
  selected: { type: Boolean, default: false },
  role: { type: String, default: null },
  aiRecommended: { type: Boolean, default: false },
})

const emit = defineEmits(['toggle'])

const ROLE_MAP = {
  champion:    { label: 'Champion',    cls: 'role-c' },
  swing:       { label: 'Swing',       cls: 'role-s' },
  stress_test: { label: 'Stress Test', cls: 'role-t' },
}

const roleBadge = computed(() => {
  if (!props.role) return null
  return ROLE_MAP[props.role] || null
})
</script>

<style scoped>
.seg-card {
  padding: 10px 14px;
  border: 0.5px solid var(--border);
  border-radius: var(--radius);
  cursor: pointer;
  background: var(--surface);
  transition: border-color 0.15s, background 0.15s;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.seg-card:hover {
  border-color: var(--border2);
  background: var(--bg2);
}

.seg-card.sel {
  border-color: var(--accent);
  background: var(--accent-bg);
}

.seg-card.ai-rec {
  border-color: var(--green);
  background: var(--green-bg);
}

.sc-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 2px;
}

.sc-check {
  width: 18px;
  height: 18px;
  border: 0.5px solid var(--border2);
  border-radius: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 0.625rem;
  color: var(--surface);
  flex-shrink: 0;
  transition: background 0.15s, border-color 0.15s;
}

.sc-check.checked {
  background: var(--accent);
  border-color: var(--accent);
}

.sc-name {
  font-size: 0.875rem;
  font-weight: 500;
  color: var(--text);
}

.seg-card.sel .sc-name { color: var(--accent2); }
.seg-card.ai-rec .sc-name { color: var(--green); }

.sc-inc {
  font-size: 0.75rem;
  color: var(--text3);
  margin-top: 1px;
}

.sc-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 4px;
}

.sc-tag {
  font-size: 0.6875rem;
  color: var(--text3);
  background: var(--bg2);
  padding: 2px 8px;
  border-radius: 6px;
}

.seg-card.sel .sc-tag { background: var(--surface); color: var(--accent2); }
.seg-card.ai-rec .sc-tag { background: var(--surface); color: var(--green); }

.sc-role {
  font-size: 0.625rem;
  font-weight: 500;
  padding: 2px 7px;
  border-radius: 6px;
  flex-shrink: 0;
}

.role-c { background: var(--green-bg); color: var(--green); }
.role-s { background: var(--amber-bg); color: var(--amber); }
.role-t { background: var(--red-bg); color: var(--red); }

.sc-reason {
  font-size: 0.75rem;
  color: var(--text2);
  font-style: italic;
  margin-top: 4px;
  line-height: 1.4;
}
</style>
