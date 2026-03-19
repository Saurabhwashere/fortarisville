/**
 * setup.js — Global test setup for Vitest + Vue Test Utils.
 *
 * Stubs browser APIs that jsdom does not implement and that
 * our Vue components depend on (navigator.clipboard, etc.).
 */

import { vi } from 'vitest'

// Stub navigator.clipboard with plain functions (not vi.fn) so they survive
// vi.restoreAllMocks() between tests. Tests that need to spy on writeText
// should use vi.spyOn(navigator.clipboard, 'writeText') within the test.
Object.defineProperty(navigator, 'clipboard', {
  value: {
    writeText: () => Promise.resolve(),
    readText: () => Promise.resolve(''),
  },
  writable: true,
  configurable: true,
})

// Suppress Vue Router warnings when router-link is stubbed
const _originalWarn = console.warn.bind(console)
globalThis.console.warn = (msg, ...args) => {
  if (typeof msg === 'string' && msg.includes('[Vue Router]')) return
  _originalWarn(msg, ...args)
}
