import test from 'node:test'
import assert from 'node:assert/strict'

process.env.TZ = 'America/Los_Angeles'

const {
  addDaysToDateTime,
  addMinutesToDateTime,
  formatWallClockDateShort,
  formatWallClockRange,
  getDayOffset,
  getTaskRangeForDay,
  parseDateParts,
} = await import('../src/utils/calendarDateTime.js')

test('parseDateParts keeps wall clock time from +08:00 payloads', () => {
  const parts = parseDateParts('2026-03-24T12:00:00+08:00')
  assert.deepEqual(parts, {
    year: 2026,
    month: 3,
    day: 24,
    hour: 12,
    minute: 0,
    second: 0,
  })
})

test('getTaskRangeForDay uses payload wall clock time instead of browser timezone', () => {
  const range = getTaskRangeForDay({
    start_at: '2026-03-24T12:00:00+08:00',
    due_date: '2026-03-24T13:30:00+08:00',
  }, '2026-03-24')

  assert.equal(range.startMinutes, 12 * 60)
  assert.equal(range.endMinutes, (13 * 60) + 30)
})

test('addMinutesToDateTime preserves wall clock dragging semantics', () => {
  assert.equal(
    addMinutesToDateTime('2026-03-24T12:00:00+08:00', 30),
    '2026-03-24T12:30:00',
  )
  assert.equal(
    addMinutesToDateTime('2026-03-24T12:00:00+08:00', -60),
    '2026-03-24T11:00:00',
  )
})

test('cross-day dragging uses day keys rather than browser timezone conversion', () => {
  assert.equal(getDayOffset('2026-03-24', '2026-03-25'), 1)
  assert.equal(
    addDaysToDateTime('2026-03-24T12:00:00+08:00', 1),
    '2026-03-25T12:00:00',
  )
})

test('formatWallClockDateShort keeps payload wall clock time instead of browser timezone', () => {
  assert.equal(
    formatWallClockDateShort('2026-03-24T12:00:00+08:00'),
    '3/24 12:00',
  )
})

test('formatWallClockRange renders same-day payload times without browser timezone drift', () => {
  assert.equal(
    formatWallClockRange('2026-03-24T12:00:00+08:00', '2026-03-24T13:30:00+08:00'),
    '3/24 12:00 - 13:30',
  )
})
