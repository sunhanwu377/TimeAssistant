function escapeHtml(value) {
  return String(value || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
}

function renderInlineMarkdown(text) {
  return escapeHtml(text)
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/`(.+?)`/g, '<code>$1</code>')
}

export function renderMarkdown(markdown) {
  const lines = String(markdown || '').split('\n')
  const blocks = []
  let listItems = []
  let tableRows = []

  const flushList = () => {
    if (!listItems.length) {
      return
    }
    blocks.push(`<ul>${listItems.map((item) => `<li>${item}</li>`).join('')}</ul>`)
    listItems = []
  }

  const flushTable = () => {
    if (tableRows.length < 2) {
      tableRows = []
      return
    }
    const [header, ...rest] = tableRows
    const body = rest.length && rest[0].every((cell) => /^:?-{3,}:?$/.test(cell))
      ? rest.slice(1)
      : rest
    const thead = `<thead><tr>${header.map((cell) => `<th>${renderInlineMarkdown(cell)}</th>`).join('')}</tr></thead>`
    const tbody = `<tbody>${body.map((row) => `<tr>${row.map((cell) => `<td>${renderInlineMarkdown(cell)}</td>`).join('')}</tr>`).join('')}</tbody>`
    blocks.push(`<table>${thead}${tbody}</table>`)
    tableRows = []
  }

  for (const rawLine of lines) {
    const line = rawLine.trim()
    if (!line) {
      flushList()
      flushTable()
      continue
    }

    if (line.startsWith('|') && line.endsWith('|')) {
      flushList()
      tableRows.push(line.slice(1, -1).split('|').map((cell) => cell.trim()))
      continue
    }

    flushTable()

    if (/^#{1,3}\s+/.test(line)) {
      flushList()
      const level = Math.min(3, line.match(/^#+/)[0].length)
      blocks.push(`<h${level}>${renderInlineMarkdown(line.replace(/^#{1,3}\s+/, ''))}</h${level}>`)
      continue
    }

    if (/^[-*]\s+/.test(line) || /^\d+\.\s+/.test(line)) {
      listItems.push(renderInlineMarkdown(line.replace(/^[-*]\s+/, '').replace(/^\d+\.\s+/, '')))
      continue
    }

    flushList()
    blocks.push(`<p>${renderInlineMarkdown(line)}</p>`)
  }

  flushList()
  flushTable()
  return blocks.join('') || '<p>暂无内容</p>'
}
