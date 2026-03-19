<template>
  <div class="hub">
    <div class="hub-header">
      <h1 class="hub-title">Synthetic Consumer Intelligence</h1>
      <p class="hub-sub">Powered by 28 calibrated Helix segments · SSR-validated methodology</p>
    </div>

    <!-- Quick Scan — primary entry point -->
    <router-link to="/quick-scan" class="quickscan-strip">
      <div class="qs-strip-left">
        <span class="qs-icon">⚡</span>
        <div>
          <div class="qs-strip-title">Quick Scan</div>
          <div class="qs-strip-sub">One text field · 60 seconds · 3 directional bullets + 5 focus group questions</div>
        </div>
      </div>
      <div class="qs-strip-cta">Start here →</div>
    </router-link>

    <!-- Main simulation tiles -->
    <div class="hub-tiles">
      <!-- Social Simulation tile -->
      <router-link to="/social" class="tile tile-social">
        <div class="tile-icon">◈</div>
        <h2 class="tile-name">Social Simulation</h2>
        <div class="tile-divider"></div>
        <p class="tile-desc">
          Multi-round population dynamics. Watch opinions form and spread across 6 communities as 500 synthetic agents interact, debate, and influence one another.
        </p>
        <ul class="tile-features">
          <li>500 agents</li>
          <li>Multi-round interaction</li>
          <li>Knowledge graph</li>
        </ul>
        <div class="tile-cta">Create Project →</div>
      </router-link>

      <!-- Agent Survey tile -->
      <router-link to="/wizard" class="tile tile-survey">
        <div class="tile-icon">◉</div>
        <h2 class="tile-name">Agent Survey</h2>
        <div class="tile-divider"></div>
        <p class="tile-desc">
          Structured insights in minutes. Select segments, ask your questions, and get SSR-calibrated scores with representative quotes and recommendations.
        </p>
        <ul class="tile-features">
          <li>27 segments</li>
          <li>AI-recommended targeting</li>
          <li>Live response feed</li>
        </ul>
        <div class="tile-cta">Start Survey →</div>
      </router-link>

      <!-- A/B Compare tile -->
      <router-link to="/compare" class="tile tile-compare">
        <div class="tile-icon">↔</div>
        <h2 class="tile-name">A/B Compare</h2>
        <div class="tile-divider"></div>
        <p class="tile-desc">
          Test two framings side by side. See which message lands better and exactly where communities diverge.
        </p>
        <ul class="tile-features">
          <li>Side-by-side scoring</li>
          <li>Community divergence map</li>
          <li>Message optimisation</li>
        </ul>
        <div class="tile-cta">Compare →</div>
      </router-link>

      <!-- Cascade tile -->
      <router-link to="/cascade" class="tile tile-cascade">
        <div class="tile-icon">📈</div>
        <h2 class="tile-name">Opinion Cascade</h2>
        <div class="tile-divider"></div>
        <p class="tile-desc">
          Model opinion shifts across time. Inject information events — media campaigns, crises, endorsements — and watch how community sentiment evolves.
        </p>
        <ul class="tile-features">
          <li>Up to 3 phases</li>
          <li>Event injection</li>
          <li>Time-series chart</li>
        </ul>
        <div class="tile-cta">Model cascade →</div>
      </router-link>
    </div>

    <!-- Validate strip -->
    <router-link to="/validate" class="validate-strip">
      <div class="validate-strip-left">
        <span class="validate-icon">✓</span>
        <div>
          <div class="validate-strip-title">Validation Mode</div>
          <div class="validate-strip-sub">Back-test against real Australian data — Voice referendum, EV policy, cost of living. Generate proof-point case studies.</div>
        </div>
      </div>
      <div class="validate-strip-cta">Validate →</div>
    </router-link>
  </div>
</template>

<script setup>
</script>

<style scoped>
.hub {
  max-width: 900px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 1.75rem;
  padding: 1rem 0 3rem;
}

.hub-header {
  text-align: center;
  padding: 1rem 0 0.5rem;
}

.hub-title {
  font-size: 2rem;
  font-weight: 700;
  color: var(--text);
  letter-spacing: -0.02em;
  margin-bottom: 0.5rem;
}

.hub-sub {
  color: var(--text3);
  font-size: 0.9375rem;
}

.hub-tiles {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 1.25rem;
}

.tile {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  padding: 2rem;
  background: var(--surface);
  border: 0.5px solid var(--border);
  border-radius: var(--radius-lg);
  text-decoration: none;
  color: inherit;
  transition: border-color 0.15s, box-shadow 0.15s, transform 0.12s;
  cursor: pointer;
}

.tile:hover {
  box-shadow: var(--shadow);
  transform: translateY(-2px);
}

.tile-icon {
  font-size: 1.75rem;
  line-height: 1;
}

.tile-social .tile-icon { color: #4a90d9; }
.tile-survey .tile-icon { color: var(--accent); }

.tile-name {
  font-size: 1.25rem;
  font-weight: 700;
  color: var(--text);
  margin: 0;
}

.tile-divider {
  height: 1px;
  background: var(--border);
}

.tile-desc {
  font-size: 0.9rem;
  color: var(--text2);
  line-height: 1.6;
  flex: 1;
}

.tile-features {
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
}

.tile-features li {
  font-size: 0.8125rem;
  color: var(--text3);
  padding-left: 1rem;
  position: relative;
}

.tile-features li::before {
  content: '·';
  position: absolute;
  left: 0;
  color: var(--border2);
}

.tile-cta {
  margin-top: 0.5rem;
  font-size: 0.875rem;
  font-weight: 600;
  letter-spacing: 0.02em;
}

.tile-social .tile-cta { color: #4a90d9; }
.tile-survey .tile-cta { color: var(--accent); }

.tile-social:hover { border-color: #4a90d9; }
.tile-survey:hover { border-color: var(--accent); }

/* Quick Scan strip */
.quickscan-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1.375rem 1.75rem;
  background: rgba(232, 93, 38, 0.1);
  border: 1px solid rgba(232, 93, 38, 0.35);
  border-radius: var(--radius-lg);
  text-decoration: none;
  color: inherit;
  transition: opacity 0.15s, transform 0.12s, border-color 0.15s;
}

.quickscan-strip:hover {
  opacity: 0.95;
  transform: translateY(-1px);
  border-color: var(--accent);
}

.qs-strip-left {
  display: flex;
  align-items: center;
  gap: 1rem;
}

.qs-icon {
  font-size: 1.5rem;
  flex-shrink: 0;
}

.qs-strip-title {
  font-size: 1rem;
  font-weight: 700;
  color: var(--text);
  margin-bottom: 0.2rem;
}

.qs-strip-sub {
  font-size: 0.8125rem;
  color: var(--text3);
}

.qs-strip-cta {
  font-size: 0.875rem;
  font-weight: 700;
  color: var(--accent);
  white-space: nowrap;
}

/* Additional tile colors */
.tile-compare .tile-icon { color: #4caf7d; }
.tile-compare .tile-cta { color: #4caf7d; }
.tile-compare:hover { border-color: #4caf7d; }

.tile-cascade .tile-icon { color: #7b6fda; }
.tile-cascade .tile-cta { color: #7b6fda; }
.tile-cascade:hover { border-color: #7b6fda; }

/* Validate strip */
.validate-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1.25rem 1.75rem;
  background: rgba(76, 175, 125, 0.07);
  border: 1px solid rgba(76, 175, 125, 0.25);
  border-radius: var(--radius-lg);
  text-decoration: none;
  color: inherit;
  transition: opacity 0.15s, transform 0.12s, border-color 0.15s;
}

.validate-strip:hover {
  opacity: 0.95;
  transform: translateY(-1px);
  border-color: #4caf7d;
}

.validate-strip-left {
  display: flex;
  align-items: center;
  gap: 1rem;
}

.validate-icon {
  font-size: 1.5rem;
  color: #4caf7d;
  flex-shrink: 0;
}

.validate-strip-title {
  font-size: 1rem;
  font-weight: 700;
  color: var(--text);
  margin-bottom: 0.2rem;
}

.validate-strip-sub {
  font-size: 0.8125rem;
  color: var(--text3);
}

.validate-strip-cta {
  font-size: 0.875rem;
  font-weight: 700;
  color: #4caf7d;
  white-space: nowrap;
}

@media (max-width: 640px) {
  .hub-tiles {
    grid-template-columns: 1fr;
  }

  .tile {
    padding: 1.5rem;
  }

  .quickscan-strip,
  .validate-strip {
    flex-direction: column;
    align-items: flex-start;
    gap: 1rem;
  }
}
</style>
