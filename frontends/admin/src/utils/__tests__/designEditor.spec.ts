import { describe, expect, it } from 'vitest'
import { blankDesignForm } from '../../types/designForm'
import { designFormPayload } from '../design/designPayload'
import { DEFAULT_PREVIEW_RATIO, SAMPLE_CONTAINERS } from '../design/sampleContent'

describe('the Design editor data', () => {
  it('sends the same fields to save and to preview, with the palette and effect settings as JSON', () => {
    const form = blankDesignForm()
    form.name = 'Summer'
    form.default_colors = [
      { id: 'a', name: 'Brand', hex: '#336699' },
      { id: 'b', name: '', hex: '#000000' }, // unnamed colors are not stored
    ]
    form.background_effect = 'star-trail'
    form.background_effect_settings = { count: 3 }
    form.aspect_ratios = ['4:3']
    const payload = designFormPayload(form)
    expect(payload.name).toBe('Summer')
    expect(JSON.parse(payload.default_colors)).toEqual([{ id: 'a', name: 'Brand', hex: '#336699' }])
    expect(JSON.parse(payload.background_effect_settings)).toEqual({ count: 3 })
    expect(JSON.parse(payload.aspect_ratios)).toEqual(['4:3'])
    form.background_effect = ''
    expect(designFormPayload(form).background_effect_settings).toBe('')
    // every transition setting the dialog edits is in it
    expect(Object.keys(payload)).toEqual(expect.arrayContaining([
      'transition', 'transition_direction', 'transition_duration_ms', 'transition_sequential', 'transition_unchanged',
      'transition_scope', 'transition_stagger', 'indicator_enabled',
    ]))
  })

  it('has fixed sample content that does not refer to anything of the instance', () => {
    expect(DEFAULT_PREVIEW_RATIO).toBe('16:9')
    const ids = Object.keys(SAMPLE_CONTAINERS)
    expect(ids.length).toBeGreaterThanOrEqual(3)
    for (const id of ids) {
      expect(id.startsWith('sample-'), id).toBe(true) // never a real container id (so Layout styles do not match)
      const c = SAMPLE_CONTAINERS[id]
      expect(c.top + c.height).toBeLessThanOrEqual(100)
      expect(c.left + c.width).toBeLessThanOrEqual(100)
      expect(c.html.length).toBeGreaterThan(10)
    }
  })
})
