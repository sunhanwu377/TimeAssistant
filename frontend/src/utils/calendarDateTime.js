export function parseDateParts(value) {
  const text = String(value || '').trim()
  const match = text.match(
    /^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2})(?::(\d{2}))?)?/,
  )
  if (!match) {
    return null
  }
  return {
    year: Number(match[1]),
    month: Number(match[2]),
    day: Number(match[3]),
    hour: Number(match[4] || 0),
    minute: Number(match[5] || 0),
    second: Number(match[6] || 0),
  }
}

export function buildWallClockDate(parts) {
  if (!parts) {
    return null
  }
  return new Date(Date.UTC(
    parts.year,
    parts.month - 1,
    parts.day,
    parts.hour || 0,
    parts.minute || 0,
    parts.second || 0,
  ))
}

export function formatWallClockDate(date, withTime = true) {
  if (!(date instanceof Date) || Number.isNaN(date.getTime())) {
    return ''
  }
  const year = date.getUTCFullYear()
  const month = String(date.getUTCMonth() + 1).padStart(2, '0')
  const day = String(date.getUTCDate()).padStart(2, '0')
  if (!withTime) {
    return `${year}-${month}-${day}`
  }
  const hour = String(date.getUTCHours()).padStart(2, '0')
  const minute = String(date.getUTCMinutes()).padStart(2, '0')
  const second = String(date.getUTCSeconds()).padStart(2, '0')
  return `${year}-${month}-${day}T${hour}:${minute}:${second}`
}

export function formatWallClockDateShort(value, options = {}) {
  const parts = parseDateParts(value)
  if (!parts) {
    return String(value || '')
  }
  const withDate = options.withDate !== false
  const dateLabel = `${parts.month}/${parts.day}`
  const timeLabel = `${String(parts.hour).padStart(2, '0')}:${String(parts.minute).padStart(2, '0')}`
  return withDate ? `${dateLabel} ${timeLabel}` : timeLabel
}

export function formatWallClockRange(startValue, endValue, options = {}) {
  const startParts = parseDateParts(startValue)
  const endParts = parseDateParts(endValue)
  if (startParts && endParts) {
    const sameDay = (
      startParts.year === endParts.year
      && startParts.month === endParts.month
      && startParts.day === endParts.day
    )
    if (sameDay) {
      return `${formatWallClockDateShort(startValue)} - ${formatWallClockDateShort(endValue, { withDate: false })}`
    }
  }
  if (startParts && endParts) {
    return `${formatWallClockDateShort(startValue)} - ${formatWallClockDateShort(endValue)}`
  }
  if (startParts) {
    return `开始 ${formatWallClockDateShort(startValue)}`
  }
  if (endParts) {
    return `截止 ${formatWallClockDateShort(endValue)}`
  }
  return ''
}

export function addDaysToDateTime(dateText, offsetDays) {
  if (!dateText) {
    return null
  }
  const date = buildWallClockDate(parseDateParts(dateText))
  if (!date || Number.isNaN(date.getTime())) {
    return dateText
  }
  date.setUTCDate(date.getUTCDate() + offsetDays)
  return formatWallClockDate(date)
}

export function addMinutesToDateTime(dateText, offsetMinutes) {
  if (!dateText) {
    return null
  }
  const date = buildWallClockDate(parseDateParts(dateText))
  if (!date || Number.isNaN(date.getTime())) {
    return dateText
  }
  date.setUTCMinutes(date.getUTCMinutes() + offsetMinutes)
  return formatWallClockDate(date)
}

export function getDayOffset(fromDayKey, toDayKey) {
  if (!fromDayKey || !toDayKey) {
    return 0
  }
  const fromDate = buildWallClockDate(parseDateParts(fromDayKey))
  const toDate = buildWallClockDate(parseDateParts(toDayKey))
  if (!fromDate || !toDate || Number.isNaN(fromDate.getTime()) || Number.isNaN(toDate.getTime())) {
    return 0
  }
  return Math.round((toDate.getTime() - fromDate.getTime()) / 86400000)
}

export function getTaskRangeForDay(task, dayKey) {
  const dayStart = buildWallClockDate(parseDateParts(`${dayKey}T00:00:00`))
  const dayEnd = buildWallClockDate(parseDateParts(`${dayKey}T23:59:59`))
  const rawStart = task.start_at ? buildWallClockDate(parseDateParts(task.start_at)) : null
  const rawEnd = task.due_date ? buildWallClockDate(parseDateParts(task.due_date)) : null

  let start = rawStart && !Number.isNaN(rawStart.getTime()) ? rawStart : null
  let end = rawEnd && !Number.isNaN(rawEnd.getTime()) ? rawEnd : null

  if (!start && end) {
    start = new Date(end)
    start.setUTCMinutes(start.getUTCMinutes() - 60)
  }
  if (start && !end) {
    end = new Date(start)
    end.setUTCMinutes(end.getUTCMinutes() + 60)
  }
  if (!start || !end) {
    return null
  }

  if (end <= start) {
    end = new Date(start)
    end.setUTCMinutes(end.getUTCMinutes() + 30)
  }

  const clippedStart = new Date(Math.max(start.getTime(), dayStart.getTime()))
  const clippedEnd = new Date(Math.min(end.getTime(), dayEnd.getTime()))
  if (clippedEnd <= clippedStart) {
    return null
  }

  const startMinutes = clippedStart.getUTCHours() * 60 + clippedStart.getUTCMinutes()
  const endMinutes = clippedEnd.getUTCHours() * 60 + clippedEnd.getUTCMinutes()
  return {
    startMinutes,
    endMinutes: Math.max(startMinutes + 30, endMinutes),
  }
}
