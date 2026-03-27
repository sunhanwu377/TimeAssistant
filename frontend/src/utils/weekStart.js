export const DEFAULT_WEEK_START_DAY = 'monday'

export function normalizeWeekStartDay(value) {
  return value === 'sunday' ? 'sunday' : DEFAULT_WEEK_START_DAY
}

export function getStartOfWeek(date, weekStartDay = DEFAULT_WEEK_START_DAY) {
  const normalized = normalizeWeekStartDay(weekStartDay)
  const next = new Date(date)
  const day = next.getDay()
  const diff = normalized === 'sunday'
    ? -day
    : (day === 0 ? -6 : 1 - day)
  next.setDate(next.getDate() + diff)
  return next
}
