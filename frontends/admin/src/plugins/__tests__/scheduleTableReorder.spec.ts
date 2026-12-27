import { mount } from '@vue/test-utils'
import { ref } from 'vue'
import { describe, expect, it, vi } from 'vitest'
import TableEditor from '@plugins/displayhive.pretalx/admin/TableEditor.vue'
import { blankPretalxTableValue } from '@plugins/displayhive.pretalx/admin/pretalxTable'

vi.mock('@/composables/useApiSources', () => ({ useApiSources: () => ({ sources: ref([]) }) }))
vi.mock('@/composables/usePluginSocket', () => ({ usePluginSocket: () => ({ rawCall: vi.fn() }) }))

const value = { ...blankPretalxTableValue(), fields: 'date|Start,title|Title,room|Stage', tracklist_columns: 'name|Name,color|Color' }
const open = (type: string) =>
  mount(TableEditor, { props: { modelValue: { ...value, type }, mode: 'edit' }, shallow: true })
const last = (w: ReturnType<typeof open>) => w.emitted('update:modelValue')!.slice(-1)[0]![0] as typeof value

describe('reordering the columns of a schedule table', () => {
  it('drags a field by its handle onto another row', async () => {
    const w = open('list')
    const handles = w.findAll('[aria-label="Move field"]')
    const rows = w.findAll('.tracklist-cols-row').filter((r) => r.find('[aria-label="Move field"]').exists())
    await handles[2]!.trigger('dragstart')
    await rows[0]!.trigger('dragover')
    expect(rows[0]!.classes()).toContain('drop-before')
    await rows[0]!.trigger('drop')
    expect(last(w).fields).toBe('room|Stage,date|Start,title|Title')
  })

  it('moves with the arrow keys, and not past the ends', async () => {
    const w = open('list')
    const handles = w.findAll('[aria-label="Move field"]')
    await handles[0]!.trigger('keydown.up')
    expect(w.emitted('update:modelValue')).toBeUndefined()
    await handles[0]!.trigger('keydown.down')
    expect(last(w).fields).toBe('title|Title,date|Start,room|Stage')
  })

  it('keeps the two lists apart', async () => {
    const w = open('list')
    const columns = w.findAll('.tracklist-cols-row').filter((r) => r.find('[aria-label="Move column"]').exists())
    await w.find('[aria-label="Move field"]').trigger('dragstart')
    await columns[1]!.trigger('drop')
    expect(w.emitted('update:modelValue')).toBeUndefined()

    await w.findAll('[aria-label="Move column"]')[1]!.trigger('dragstart')
    await columns[0]!.trigger('drop')
    expect(last(w).tracklist_columns).toBe('color|Color,name|Name')
  })
})

describe('options that need certain columns', () => {
  const shown = (fields: string, type = 'list') => {
    const w = mount(TableEditor, { props: { modelValue: { ...value, fields, type }, mode: 'edit' }, shallow: true })
    const visible = (id: string) => (w.find(`[inputid="${id}"]`).element.closest('.pretalx-option-row') as HTMLElement).style.display !== 'none'
    return { author: visible('pretalx-author-under-title'), color: visible('pretalx-tracks-by-color') }
  }

  it('shows them only when the columns they act on are there', () => {
    expect(shown('date|Start,title|Title')).toEqual({ author: false, color: false })
    expect(shown('title|Title,person|Who,track|Track')).toEqual({ author: true, color: true })
    expect(shown('person|Who,color|C')).toEqual({ author: false, color: false })
    expect(shown('')).toEqual({ author: false, color: true }) // the renderer's own columns
    expect(shown('title|Title,person|Who,track|Track', 'tracklist')).toEqual({ author: false, color: false })
  })
})
