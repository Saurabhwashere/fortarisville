<template>
  <div id="app-shell">
    <nav class="app-nav">
      <div class="nav-brand">
        <router-link to="/" class="brand-link">Fortaris</router-link>
        <span class="brand-tag">Population Simulation</span>
      </div>
      <div class="nav-links">
        <router-link to="/quick-scan" class="nav-link">Quick Scan</router-link>
        <router-link to="/wizard" class="nav-link">Survey</router-link>
        <router-link to="/compare" class="nav-link">Compare</router-link>
        <router-link to="/cascade" class="nav-link">Cascade</router-link>
        <router-link to="/validate" class="nav-link">Validate</router-link>
      </div>
    </nav>

    <main class="app-main">
      <router-view v-slot="{ Component }">
        <transition name="page" mode="out-in">
          <component :is="Component" />
        </transition>
      </router-view>
    </main>
  </div>
</template>

<script setup>
</script>

<style>
*,
*::before,
*::after {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
}

body {
  font-family: 'DM Sans', system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
  background: var(--bg);
  color: var(--text);
  min-height: 100vh;
  line-height: 1.6;
  -webkit-font-smoothing: antialiased;
}

#app-shell {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
}

.app-nav {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 2rem;
  height: 56px;
  background: var(--nav-bg);
  border-bottom: 2px solid var(--accent);
  position: sticky;
  top: 0;
  z-index: 100;
}

.nav-brand {
  display: flex;
  align-items: baseline;
  gap: 0.75rem;
}

.brand-link {
  color: #ffffff;
  text-decoration: none;
  font-size: 1.25rem;
  font-weight: 700;
  letter-spacing: 0.05em;
  text-transform: uppercase;
}

.brand-link:hover {
  color: var(--accent);
}

.brand-tag {
  color: #8899aa;
  font-size: 0.75rem;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.nav-links {
  display: flex;
  gap: 1.5rem;
}

.nav-link {
  color: #8a9aaa;
  text-decoration: none;
  font-size: 0.875rem;
  font-weight: 500;
  padding: 0.25rem 0.5rem;
  border-radius: 4px;
  transition: color 0.15s, background 0.15s;
}

.nav-link:hover,
.nav-link.router-link-active {
  color: #ffffff;
  background: rgba(232, 93, 38, 0.15);
}

.app-main {
  flex: 1;
  padding: 2rem 1.5rem;
}

/* Page transitions */
.page-enter-active,
.page-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}

.page-enter-from {
  opacity: 0;
  transform: translateY(8px);
}

.page-leave-to {
  opacity: 0;
  transform: translateY(-8px);
}
</style>
