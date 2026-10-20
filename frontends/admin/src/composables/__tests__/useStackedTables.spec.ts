import { describe, expect, it } from 'vitest'
import { labelCells } from '../useStackedTables'

const table = (html: string): HTMLElement => {
  document.body.innerHTML = `<div class="p-datatable stack-on-phone">${html}</div>`
  return document.querySelector('.p-datatable') as HTMLElement
}

const HEAD = `<thead><tr><th>ID</th><th><span class="p-datatable-column-title">Name</span></th><th>Active</th><th></th></tr></thead>`

describe('labelling the cells of a table that becomes cards', () => {
  it('puts the header texts on the cells and makes the first labelled one (not the ID) the card title', () => {
    const t = table(`<table>${HEAD}<tbody><tr><td>7</td><td>Lobby</td><td>yes</td><td><button>Edit</button></td></tr></tbody></table>`)
    labelCells(t)
    const cells = Array.from(t.querySelectorAll<HTMLElement>('tbody td'))
    expect(cells.map((c) => c.dataset.label)).toEqual(['ID', 'Name', 'Active', ''])
    expect(cells.map((c) => c.dataset.cardTitle)).toEqual([undefined, '1', undefined, undefined])
  })

  it('leaves rows that span the table alone (the empty message, an expanded row)', () => {
    const t = table(`<table>${HEAD}<tbody>
      <tr><td colspan="4">Nothing here</td></tr>
      <tr class="p-datatable-row-expansion"><td>preview</td></tr></tbody></table>`)
    labelCells(t)
    expect(t.querySelectorAll('[data-label]')).toHaveLength(0)
  })

  it('labels again after the rows were redrawn, and moves the title if the columns changed', () => {
    const t = table(`<table>${HEAD}<tbody><tr><td>1</td><td>A</td><td>x</td><td></td></tr></tbody></table>`)
    labelCells(t)
    t.querySelector('tbody')!.innerHTML = '<tr><td>2</td><td>B</td><td>y</td><td></td></tr><tr><td>3</td><td>C</td><td>z</td><td></td></tr>'
    labelCells(t)
    expect(Array.from(t.querySelectorAll<HTMLElement>('td[data-card-title]')).map((c) => c.textContent)).toEqual(['B', 'C'])
  })
})
