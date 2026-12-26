import type { AdminPluginHost } from '@/plugins/types'
import Editor from './Editor.vue'

const LINECOUNT = 8

export default (host: AdminPluginHost) => {
  host.fieldHandlers.add({
    id: 'departures',
    label: 'Departures',
    editor: Editor,
    defaults: (name) => ({ [name]: '', [`${name}__linecount`]: LINECOUNT, [`${name}__empty_text`]: '' }),
    blankDefault: () => JSON.stringify({ source: '', linecount: LINECOUNT, empty_text: '' }),
    container: {
      unpack: (packed) => {
        try {
          const p = JSON.parse(packed || '{}')
          return { default: p.source || '', default__linecount: p.linecount ?? LINECOUNT, default__empty_text: p.empty_text || '' }
        } catch {
          return { default: '', default__linecount: LINECOUNT, default__empty_text: '' }
        }
      },
      pack: (f) => JSON.stringify({ source: f.default ?? '', linecount: f.default__linecount ?? LINECOUNT, empty_text: f.default__empty_text ?? '' }),
    },
  })
}
