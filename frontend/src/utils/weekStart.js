export const DEFAULT_WEEK_START_DAY = 'monday'
export const WEEKDAY_LABELS = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']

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

export function getWeekendWeekdays(weekStartDay = DEFAULT_WEEK_START_DAY) {
  return normalizeWeekStartDay(weekStartDay) === 'sunday' ? [4, 5] : [5, 6]
}

export function getWorkdayWeekdays(weekStartDay = DEFAULT_WEEK_START_DAY) {
  const weekend = new Set(getWeekendWeekdays(weekStartDay))
  return WEEKDAY_LABELS.map((_, index) => index).filter((index) => !weekend.has(index))
}

export function getWeekStartDayLabel(weekStartDay = DEFAULT_WEEK_START_DAY) {
  return normalizeWeekStartDay(weekStartDay) === 'sunday' ? '周日' : '周一'
}

export function getWorkdayLabelText(weekStartDay = DEFAULT_WEEK_START_DAY) {
  return getWorkdayWeekdays(weekStartDay).map((index) => WEEKDAY_LABELS[index]).join('、')
}

export function getWeekendLabelText(weekStartDay = DEFAULT_WEEK_START_DAY) {
  return getWeekendWeekdays(weekStartDay).map((index) => WEEKDAY_LABELS[index]).join('、')
}
