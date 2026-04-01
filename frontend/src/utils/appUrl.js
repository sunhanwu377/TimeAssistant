const TASK_PAGE_PARAM_KEYS = [
  'view',
  'proposal',
  'report',
  'section',
  'task_view',
  'calendar_mode',
  'scope',
  'list',
  'group',
  'tag',
  'task',
  'completed',
]

export function normalizeLoggedOutUrl(currentHref) {
  const url = new URL(currentHref)
  url.pathname = '/'
  for (const key of TASK_PAGE_PARAM_KEYS) {
    url.searchParams.delete(key)
  }
  return `${url.pathname}${url.search}${url.hash}`
}
