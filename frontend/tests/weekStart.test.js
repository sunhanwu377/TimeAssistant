import test from 'node:test'
import assert from 'node:assert/strict'

const {
  getStartOfWeek,
  getWeekendWeekdays,
  getWorkdayWeekdays,
  getWorkdayLabelText,
  getWeekendLabelText,
} = await import('../src/utils/weekStart.js')

test('getStartOfWeek uses sunday preference when requested', () => {
  const start = getStartOfWeek(new Date('2026-03-27T12:00:00'), 'sunday')
  assert.equal(start.getFullYear(), 2026)
  assert.equal(start.getMonth(), 2)
  assert.equal(start.getDate(), 22)
})

test('workday and weekend labels follow week start preference', () => {
  assert.deepEqual(getWeekendWeekdays('monday'), [5, 6])
  assert.deepEqual(getWeekendWeekdays('sunday'), [4, 5])
  assert.deepEqual(getWorkdayWeekdays('sunday'), [0, 1, 2, 3, 6])
  assert.equal(getWorkdayLabelText('sunday'), '周一、周二、周三、周四、周日')
  assert.equal(getWeekendLabelText('sunday'), '周五、周六')
})
