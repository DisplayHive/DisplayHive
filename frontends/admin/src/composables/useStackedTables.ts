/**
 * Tables as cards on a phone. On a screen up to 640px wide a table marked `class="stack-on-phone"` is drawn as a list of
 * cards (assets/shell/responsive.css): each row a card, each cell a line "Label  value". The labels are the column
 * headers, which the DataTable does not put on its cells, so they are copied onto every cell here (`data-label`) — after
 * every change of the page, since a table redraws its rows when its data, page or sorting changes.
 *
 * The first cell with a label that is not "ID" and has some text becomes the card's title (`data-card-title`), the "ID" cell is left out.
 * Rows that span the whole table (an expanded row, the empty message) are left alone.
 */

const PHONE = '(max-width: 640px)'

/** Put the header texts of *table* onto the cells of its rows. */
export function labelCells(table: HTMLElement): void {
  const labels = Array.from(table.querySelectorAll<HTMLElement>('thead th')).map((th) =>
    (th.querySelector('.p-datatable-column-title')?.textContent ?? th.textContent ?? '').trim(),
  )
  for (const row of Array.from(table.querySelectorAll<HTMLElement>('tbody > tr'))) {
    if (row.classList.contains('p-datatable-row-expansion')) continue
    const cells = Array.from(row.children).filter((c): c is HTMLElement => c.tagName === 'TD')
    if (cells.length === 1 && cells[0].hasAttribute('colspan')) continue
    let titled = false
    cells.forEach((cell, index) => {
      const label = labels[index] ?? ''
      if (cell.dataset.label !== label) cell.dataset.label = label
      // A toggle or a button has no text: it cannot be the heading.
      const isTitle = !titled && label !== '' && label !== 'ID' && (cell.textContent ?? '').trim() !== ''
      if (isTitle) titled = true
      if (isTitle) cell.dataset.cardTitle = '1'
      else delete cell.dataset.cardTitle
    })
  }
}

/** Keep every `.stack-on-phone` table labelled while the screen is a phone's. Returns a function that stops. */
export function installStackedTables(): () => void {
  if (typeof window === 'undefined' || !window.matchMedia) return () => {}
  const query = window.matchMedia(PHONE)
  let frame = 0
  const run = () => {
    frame = 0
    if (!query.matches) return
    document.querySelectorAll<HTMLElement>('.p-datatable.stack-on-phone').forEach(labelCells)
  }
  const schedule = () => {
    if (!frame) frame = requestAnimationFrame(run)
  }
  const observer = new MutationObserver(schedule)
  observer.observe(document.body, { childList: true, subtree: true, characterData: true })
  query.addEventListener('change', schedule)
  schedule()
  return () => {
    observer.disconnect()
    query.removeEventListener('change', schedule)
    if (frame) cancelAnimationFrame(frame)
  }
}
