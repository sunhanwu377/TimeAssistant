export function pickWeeklyReportId(currentSelectedId, weeklyReports, currentWeekReportId = '') {
  const normalizedCurrent = String(currentSelectedId || '')
  const normalizedCurrentWeek = String(currentWeekReportId || '')
  const availableIds = new Set(
    Array.isArray(weeklyReports)
      ? weeklyReports.map((item) => String(item?.id || '')).filter(Boolean)
      : [],
  )

  if (normalizedCurrent && (availableIds.has(normalizedCurrent) || normalizedCurrent === normalizedCurrentWeek)) {
    return normalizedCurrent
  }
  if (normalizedCurrentWeek) {
    return normalizedCurrentWeek
  }
  if (Array.isArray(weeklyReports) && weeklyReports.length) {
    return String(weeklyReports[0]?.id || '')
  }
  return ''
}
