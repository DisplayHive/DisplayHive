<script setup lang="ts">
import { computed, onMounted, onUnmounted } from 'vue'
import type { DesignForm } from '../../types/designForm'
import { useDefaultColors, colorRefFor } from '../../composables/designs/useDefaultColors'
import { useSocket } from '../../composables/useSocket'
import { useFontsStore } from '../../stores/fonts'
import { FONT_PROPERTIES, type FontProperty } from '../../utils/design/containerFontProperties'
import DesignPanel from './DesignPanel.vue'
import ColorPicker from '../ui/ColorPicker.vue'
import ColorPalettePicker from '../ui/ColorPalettePicker.vue'
import Button from 'primevue/button'
import Select from 'primevue/select'
import InputNumber from 'primevue/inputnumber'

// Font styles applied to every container via `.dh-container`. A (property, value) pair per
// Design, not keyed by container. Precedence: these global ones < per-container overrides
// (Layout editor) < the Design's own hand-written CSS (see upd_content.py).
const form = defineModel<DesignForm>('form', { required: true })
const { resolveColorRef, colorDisplayLabel } = useDefaultColors(form)
const { on, off, emit } = useSocket()
const fontsStore = useFontsStore()

// Font Family also offers user-uploaded custom fonts (Designs → More actions → Custom Fonts).
const fontPropertiesWithCustomFonts = computed<FontProperty[]>(() =>
  FONT_PROPERTIES.map((p) =>
    p.key === 'font-family'
      ? { ...p, options: [...(p.options ?? []), ...fontsStore.fontOptions] }
      : p,
  ),
)

// The values live in the form (`form.global_styles`): they are saved with the design and shown in the live
// preview, and nothing reaches the screens before that. Loaded from the stored ones when the panel appears.
const getStyles = (): Record<string, string> => form.value.global_styles ?? {}

// A stored value that no longer matches its property's current input type
// (e.g. "xx-small" for font-size after it changed from a keyword dropdown to
// a vh number) can't be shown OR cleared by that control. Discarding it on
// load turns "invisible stale value" into a visible "not set".
const isValidForType = (type: FontProperty['type'], value: string): boolean => {
  if (!value) return true
  if (type === 'vh-number') return /^-?\d+(\.\d+)?vh$/.test(value)
  if (type === 'color') return /^#[0-9a-fA-F]{6}$/.test(value)
  return true
}

const handleGlobalStyles = (data: { design_id?: number; data?: Record<string, string> }) => {
  // Only the first answer fills the form: a later one (another request for the same design) must not wipe an edit.
  if (!data || data.design_id !== form.value.id || form.value.global_styles !== null) return
  const styles: Record<string, string> = { ...data.data }
  for (const p of FONT_PROPERTIES) {
    const v = styles[p.key]
    if (v && !isValidForType(p.type, v)) delete styles[p.key]
  }
  form.value.global_styles = styles
}

onMounted(() => {
  on('displayhive:admin:stc:design_global_styles', handleGlobalStyles)
  if (form.value.id && form.value.global_styles === null) {
    emit('displayhive:admin:cts:get_design_global_styles', { design_id: form.value.id })
  }
  fontsStore.ensureLoaded()
})
onUnmounted(() => off('displayhive:admin:stc:design_global_styles', handleGlobalStyles))

const getValue = (prop: string): string => getStyles()[prop] ?? ''

const setValue = (prop: string, value: string | undefined) => {
  // Not loaded yet: a change now would be lost to (or wipe) the stored values — wait for them.
  if (form.value.global_styles === null) return
  form.value.global_styles = { ...form.value.global_styles, [prop]: value || '' }
}

const getVhNumber = (prop: string): number | null => {
  const raw = getValue(prop)
  if (!raw) return null
  const n = parseFloat(raw)
  return isNaN(n) ? null : n
}
const setVhValue = (prop: string, n: number | null | undefined) => {
  setValue(prop, n == null ? '' : `${n}vh`)
}
const getColorHex = (prop: string): string => {
  const raw = getValue(prop)
  return raw ? resolveColorRef(raw).replace(/^#/, '') : ''
}
const setColorHex = (prop: string, hex: string | undefined) => {
  setValue(prop, hex ? `#${hex}` : '')
}
</script>

<template>
  <DesignPanel
    title="Global Styles"
    description="Applies to every container via the shared .dh-container class. Loses to anything in the CSS editor below. Per-container styling is edited in the Layout editor's Container Design card."
    header-tour="designs-global-styles-header"
  >
    <div class="font-properties-grid">
      <div v-for="p in fontPropertiesWithCustomFonts" :key="p.key" class="field">
        <label>{{ p.label }}</label>
        <InputNumber
          v-if="p.type === 'vh-number'"
          :model-value="getVhNumber(p.key)"
          :min="0" :max="50" :step="0.1" :max-fraction-digits="2"
          suffix=" vh"
          size="small"
          class="w-full"
          @update:model-value="(v) => setVhValue(p.key, v)"
        />
        <div v-else-if="p.type === 'color'" class="color-field-row">
          <ColorPicker
            :model-value="getColorHex(p.key)"
            @update:model-value="(v) => setColorHex(p.key, v)"
          />
          <ColorPalettePicker :palette="form.default_colors" @select="(c) => setValue(p.key, colorRefFor(c.id))" />
          <span class="color-field-value">{{ colorDisplayLabel(getValue(p.key)) }}</span>
          <Button
            v-if="getColorHex(p.key)"
            icon="pi pi-times" text size="small" title="Clear"
            @click="setColorHex(p.key, '')"
          />
        </div>
        <Select
          v-else
          :model-value="getValue(p.key)"
          :options="p.options"
          optionLabel="label"
          optionValue="value"
          editable
          size="small"
          class="w-full"
          @update:model-value="(v: string | undefined) => setValue(p.key, v)"
        />
      </div>
    </div>
  </DesignPanel>
</template>

<style scoped src="./design-panel.css"></style>
<style scoped>
</style>
