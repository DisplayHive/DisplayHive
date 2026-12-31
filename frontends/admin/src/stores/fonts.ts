import { ref, computed } from 'vue'
import { defineStore } from 'pinia'
import { useSocket } from '../composables/useSocket'
import type { CustomFont } from '../types/models'
import type { FontOption } from '../utils/design/containerFontProperties'

/**
 * User-uploaded custom fonts (Designs → More actions → Custom Fonts, backed by
 * /admin/api/fonts/upload and the displayhive:admin:*font Socket.IO events).
 * The server pushes the refreshed list as displayhive:admin:stc:upd_fonts after
 * every mutation, so one store keeps every Font Family dropdown (Global Styles
 * and the Layout editor's Container Design) in sync.
 */
export const useFontsStore = defineStore('fonts', () => {
  const { on, emit } = useSocket()

  const fonts = ref<CustomFont[]>([])
  const loading = ref(false)
  const loaded = ref(false)

  const handleFonts = (data: { data?: CustomFont[] }) => {
    fonts.value = Array.isArray(data?.data) ? data.data : []
    loading.value = false
    loaded.value = true
  }

  on('displayhive:admin:stc:upd_fonts', handleFonts)

  const fetch = () => {
    if (loading.value) return
    loading.value = true
    emit('displayhive:admin:cts:get_fonts')
  }

  /** Fetch once when a Font Family dropdown appears; a no-op once loaded. */
  const ensureLoaded = () => {
    if (!loaded.value && !loading.value) fetch()
  }

  /** Forget everything held for the session that ended (logout). */
  const reset = () => {
    fonts.value = []
    loading.value = false
    loaded.value = false
  }

  /** Options appended to the Font Family dropdown (value is the backend's CSS font-family). */
  const fontOptions = computed<FontOption[]>(() =>
    fonts.value
      .filter((f) => !!f.css_value)
      .map((f) => ({ label: `${f.name} (custom)`, value: f.css_value })),
  )

  return { fonts, loading, loaded, fetch, ensureLoaded, reset, fontOptions }
})
