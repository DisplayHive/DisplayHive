import type { AdminPluginHost } from '@/plugins/types'
import Editor from './Editor.vue'

export default (host: AdminPluginHost) => {
  host.fieldHandlers.add({
    id: 'stream',
    label: 'Stream (HLS, DASH, Video)',
    editor: Editor,
    defaults: (name) => ({ [name]: '', [`${name}__type`]: 'auto', [`${name}__sound`]: false, [`${name}__fit`]: 'contain' }),
    blankDefault: () => JSON.stringify({ url: '', type: 'auto', sound: false, fit: 'contain' }),
    container: {
      unpack: (packed) => {
        let p: Record<string, unknown> = {}
        try { p = JSON.parse(packed || '{}') } catch { p = { url: packed } }
        return { default: p.url || '', default__type: p.type || 'auto', default__sound: !!p.sound, default__fit: p.fit || 'contain' }
      },
      pack: (f) => JSON.stringify({
        url: f.default ?? '', type: f.default__type || 'auto', sound: !!f.default__sound, fit: f.default__fit || 'contain',
      }),
    },
  })
}
