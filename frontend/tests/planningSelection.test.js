import test from 'node:test'
import assert from 'node:assert/strict'

const { pickWeeklyReportId } = await import('../src/utils/planningSelection.js')

test('pickWeeklyReportId keeps an explicitly selected historical report', () => {
  assert.equal(
    pickWeeklyReportId('42', [{ id: 42 }, { id: 99 }], '99'),
    '42',
  )
})

test('pickWeeklyReportId falls back to current week report when selection is missing', () => {
  assert.equal(
    pickWeeklyReportId('', [{ id: 42 }, { id: 99 }], '99'),
    '99',
  )
})

test('pickWeeklyReportId falls back to first available report when current week report is absent', () => {
  assert.equal(
    pickWeeklyReportId('404', [{ id: 42 }, { id: 99 }], ''),
    '42',
  )
})

test('pickWeeklyReportId returns empty string when no report is available', () => {
  assert.equal(pickWeeklyReportId('', [], ''), '')
})
