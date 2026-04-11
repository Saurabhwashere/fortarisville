<template>
  <div class="hub">
    <div class="hub-header">
      <h1 class="hub-title">Test decisions before you make them</h1>
      <p class="hub-sub">Simulate how your workforce thinks — before you announce anything</p>
    </div>

    <!-- Decision prompt strip — primary entry point -->
    <div class="prompt-strip">
      <label class="prompt-label">What are you thinking about changing?</label>
      <div class="prompt-row">
        <input
          v-model="promptText"
          class="prompt-input"
          type="text"
          placeholder="e.g. 4-day work week · return to office · new bonus structure · team restructure"
          @keydown.enter="runQuickTest"
        />
        <button class="prompt-btn" :disabled="!promptText.trim()" @click="runQuickTest">
          Quick Test →
        </button>
      </div>
    </div>

    <!-- Main mode tiles -->
    <div class="hub-tiles">
      <!-- Decision Test tile -->
      <router-link to="/decision-test" class="tile tile-decision">
        <div class="tile-icon">◈</div>
        <h2 class="tile-name">Decision Test</h2>
        <div class="tile-divider"></div>
        <p class="tile-desc">
          Full simulation. See how every segment of your workforce reacts, what they'll say, and where the friction will come from.
        </p>
        <ul class="tile-features">
          <li>500 agents</li>
          <li>Multi-round interaction</li>
          <li>Segment breakdown</li>
        </ul>
        <div class="tile-cta">Run Decision Test →</div>
      </router-link>

      <!-- Pulse Survey tile -->
      <router-link to="/wizard" class="tile tile-survey">
        <div class="tile-icon">◉</div>
        <h2 class="tile-name">Pulse Survey</h2>
        <div class="tile-divider"></div>
        <p class="tile-desc">
          Structured questions across role segments. Get scored responses with representative quotes in minutes.
        </p>
        <ul class="tile-features">
          <li>25 segments</li>
          <li>AI-targeted</li>
          <li>Live response feed</li>
        </ul>
        <div class="tile-cta">Start Pulse Survey →</div>
      </router-link>

      <!-- Message Compare tile -->
      <router-link to="/compare" class="tile tile-compare">
        <div class="tile-icon">↔</div>
        <h2 class="tile-name">Message Compare</h2>
        <div class="tile-divider"></div>
        <p class="tile-desc">
          Test two framings of the same change side by side. See which lands better and exactly where each segment diverges.
        </p>
        <ul class="tile-features">
          <li>Side-by-side scoring</li>
          <li>Segment divergence map</li>
          <li>Message optimisation</li>
        </ul>
        <div class="tile-cta">Compare →</div>
      </router-link>

      <!-- Opinion Cascade tile -->
      <router-link to="/cascade" class="tile tile-cascade">
        <div class="tile-icon">📈</div>
        <h2 class="tile-name">Opinion Cascade</h2>
        <div class="tile-divider"></div>
        <p class="tile-desc">
          Model how sentiment shifts as you roll out the change in phases. Inject events — comms campaigns, manager briefings, town halls.
        </p>
        <ul class="tile-features">
          <li>Up to 3 phases</li>
          <li>Event injection</li>
          <li>Time-series chart</li>
        </ul>
        <div class="tile-cta">Model cascade →</div>
      </router-link>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()
const promptText = ref('')

function runQuickTest() {
  if (!promptText.value.trim()) return
  router.push({ name: 'quicktest', query: { q: promptText.value.trim() } })
}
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

/* Decision prompt strip */
.prompt-strip {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  padding: 1.375rem 1.75rem;
  background: rgba(232, 93, 38, 0.08);
  border: 1px solid rgba(232, 93, 38, 0.3);
  border-radius: var(--radius-lg);
}

.prompt-label {
  font-size: 0.875rem;
  font-weight: 600;
  color: var(--text2);
}

.prompt-row {
  display: flex;
  gap: 0.75rem;
}

.prompt-input {
  flex: 1;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 8px;
  color: var(--text);
  font-family: inherit;
  font-size: 0.9375rem;
  padding: 0.625rem 0.875rem;
  transition: border-color 0.15s;
}

.prompt-input:focus {
  outline: none;
  border-color: var(--accent);
}

.prompt-input::placeholder {
  color: var(--text3);
  font-size: 0.875rem;
}

.prompt-btn {
  background: var(--accent);
  color: #fff;
  border: none;
  border-radius: 8px;
  font-size: 0.9375rem;
  font-weight: 600;
  padding: 0.625rem 1.25rem;
  cursor: pointer;
  white-space: nowrap;
  transition: opacity 0.15s;
  flex-shrink: 0;
}

.prompt-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.prompt-btn:not(:disabled):hover {
  opacity: 0.88;
}

/* Mode tiles */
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

.tile-decision .tile-icon { color: #4a90d9; }
.tile-survey .tile-icon  { color: var(--accent); }
.tile-compare .tile-icon { color: #4caf7d; }
.tile-cascade .tile-icon { color: #7b6fda; }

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

.tile-decision .tile-cta { color: #4a90d9; }
.tile-survey .tile-cta  { color: var(--accent); }
.tile-compare .tile-cta { color: #4caf7d; }
.tile-cascade .tile-cta { color: #7b6fda; }

.tile-decision:hover { border-color: #4a90d9; }
.tile-survey:hover   { border-color: var(--accent); }
.tile-compare:hover  { border-color: #4caf7d; }
.tile-cascade:hover  { border-color: #7b6fda; }

@media (max-width: 640px) {
  .hub-tiles {
    grid-template-columns: 1fr;
  }

  .tile {
    padding: 1.5rem;
  }

  .prompt-row {
    flex-direction: column;
  }
}
</style>
