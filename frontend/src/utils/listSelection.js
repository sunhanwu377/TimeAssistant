export function pickDefaultListId(lists) {
  if (!Array.isArray(lists) || !lists.length) {
    return ''
  }
  const inbox = lists.find((item) => String(item?.name || '').trim().toLowerCase() === 'inbox')
  return String((inbox || lists[0])?.id || '')
}
