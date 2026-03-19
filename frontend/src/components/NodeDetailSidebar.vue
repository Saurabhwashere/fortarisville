<template>
  <transition name="slide">
    <div v-if="node" class="node-sidebar">
      <button class="close-btn" @click="$emit('close')" aria-label="Close">✕</button>
      <div class="sidebar-type" :style="{ color: color }">{{ node.group }}</div>
      <h3 class="sidebar-label">{{ node.label }}</h3>
      <p v-if="node.title && node.title !== node.label" class="sidebar-summary">
        {{ node.title }}
      </p>
    </div>
  </transition>
</template>

<script setup>
defineProps({
  node: { type: Object, default: null },
  color: { type: String, default: '#4a90d9' },
})
defineEmits(['close'])
</script>

<style scoped>
.node-sidebar {
  position: absolute;
  bottom: 1rem;
  right: 1rem;
  width: 240px;
  background: #ffffff;
  border: 1px solid #e0e6ef;
  border-left: 3px solid v-bind(color);
  border-radius: 8px;
  padding: 1rem;
  box-shadow: 0 4px 12px rgba(0,0,0,0.08);
  z-index: 10;
}

.close-btn {
  position: absolute;
  top: 0.5rem;
  right: 0.5rem;
  background: none;
  border: none;
  cursor: pointer;
  font-size: 0.75rem;
  color: #889;
  padding: 0.2rem 0.4rem;
  border-radius: 4px;
  line-height: 1;
}

.close-btn:hover {
  background: #f0f4f8;
  color: #1a1a2e;
}

.sidebar-type {
  font-size: 0.65rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  margin-bottom: 0.3rem;
}

.sidebar-label {
  font-size: 0.9375rem;
  font-weight: 700;
  color: #1a1a2e;
  margin: 0 0 0.5rem;
  padding-right: 1.25rem;
}

.sidebar-summary {
  font-size: 0.8125rem;
  color: #556677;
  line-height: 1.55;
  margin: 0;
}

.slide-enter-active,
.slide-leave-active {
  transition: opacity 0.2s, transform 0.2s;
}

.slide-enter-from,
.slide-leave-to {
  opacity: 0;
  transform: translateY(8px);
}
</style>
