import test from 'node:test'
import assert from 'node:assert/strict'

const { normalizeLoggedOutUrl } = await import('../src/utils/appUrl.js')

test('normalizeLoggedOutUrl sends expired-session deep links back to root login page', () => {
  assert.equal(
    normalizeLoggedOutUrl('https://example.com/planning?proposal=42&view=weekly'),
    '/',
  )
})

test('normalizeLoggedOutUrl keeps reset-password parameters while clearing app page state', () => {
  assert.equal(
    normalizeLoggedOutUrl('https://example.com/settings?section=notifications&auth_mode=reset&reset_token=abc123'),
    '/?auth_mode=reset&reset_token=abc123',
  )
})
