import test from 'node:test'
import assert from 'node:assert/strict'

const { pickDefaultListId } = await import('../src/utils/listSelection.js')

test('pickDefaultListId prefers Inbox when available', () => {
  assert.equal(pickDefaultListId([
    { id: 2, name: 'Today' },
    { id: 5, name: 'Inbox' },
  ]), '5')
})

test('pickDefaultListId falls back to first list when Inbox is missing', () => {
  assert.equal(pickDefaultListId([
    { id: 2, name: 'Today' },
    { id: 5, name: 'Next' },
  ]), '2')
})

test('pickDefaultListId returns empty string for empty input', () => {
  assert.equal(pickDefaultListId([]), '')
})
