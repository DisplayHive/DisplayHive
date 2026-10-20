<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { DesignForm } from '../../types/designForm'
import { designFormPayload } from '../../utils/design/designPayload'
import { buildDesignPreviewSrcdoc, type DesignPreviewPayload, type PreviewContainer } from '../../utils/design/designPreview'
import { DEFAULT_PREVIEW_RATIO, SAMPLE_CONTAINERS } from '../../utils/design/sampleContent'
import { useAck } from '../../composables/useAck'
import PreviewFrame from '../ui/PreviewFrame.vue'
import Select from 'primevue/select'

// The Design dialog's live preview: the design as it is being edited (saved or not) behind sample content. By default
// that is a made-up slide (utils/design/sampleContent.ts, not from this instance); the person can pick one of the
// instance's own content elements instead, shown with its real layout. The server assembles the CSS the screens would
// get (preview_design), without saving anything.
const form = defineModel<DesignForm>('form', { required: true })
const { request } = useAck()

const GENERIC = 'generic'
const sampleId = ref<string | number>(GENERIC)
interface InstanceSample { id: number; title: string; active: boolean; contenttype: string }
const instanceSamples = ref<InstanceSample[]>([])
const sampleOptions = computed(() => [
  { label: 'Generic sample content', value: GENERIC },
  ...instanceSamples.value.map((s) => ({
    label: `${s.title} · ${s.contenttype}${s.active ? '' : ' (inactive)'}`,
    value: s.id,
  })),
])
// Needs the right to see content: without it the list is not offered and only the generic sample remains.
onMounted(async () => {
  const ack = await request<{ success: boolean; samples?: InstanceSample[] }>('displayhive:admin:cts:get_design_preview_samples', {}, { onError: () => {} })
  instanceSamples.value = ack?.samples ?? []
})

const ratio = ref(DEFAULT_PREVIEW_RATIO)
const ratios = computed(() => [DEFAULT_PREVIEW_RATIO, ...form.value.aspect_ratios.filter((r) => r !== DEFAULT_PREVIEW_RATIO)])
const ratioParts = computed(() => {
  const [w, h] = ratio.value.split(':').map(Number)
  return w > 0 && h > 0 ? { w, h } : { w: 16, h: 9 }
})
// As wide as the pane allows, but never taller than the window can show (portrait ratios).
const stageStyle = computed(() => ({
  aspectRatio: `${ratioParts.value.w} / ${ratioParts.value.h}`,
  width: `min(100%, calc(56vh * ${ratioParts.value.w} / ${ratioParts.value.h}))`,
}))

const srcdoc = ref('')
const problem = ref('')
const loading = ref(false)
let timer: ReturnType<typeof setTimeout> | null = null
let latest = 0

const refresh = async () => {
  const mine = ++latest
  loading.value = true
  const own = sampleId.value !== GENERIC
  const ack = await request<{ success: boolean; design?: DesignPreviewPayload; containers?: Record<string, PreviewContainer> | null }>(
    'displayhive:admin:cts:preview_design',
    own
      ? { ...designFormPayload(form.value), sample_content_id: sampleId.value, aspect_ratio: ratio.value }
      : designFormPayload(form.value),
    { onError: (message) => (problem.value = message) },
  )
  if (mine !== latest) return
  loading.value = false
  if (!ack?.design) return
  problem.value = ''
  srcdoc.value = await buildDesignPreviewSrcdoc(ack.design, own ? (ack.containers ?? {}) : SAMPLE_CONTAINERS)
}

// Every change in the form asks again, a little after the last keystroke.
watch(
  () => JSON.stringify([designFormPayload(form.value), sampleId.value, sampleId.value === GENERIC ? '' : ratio.value]),
  () => {
    if (timer) clearTimeout(timer)
    timer = setTimeout(refresh, 350)
  },
  { immediate: true },
)
onBeforeUnmount(() => {
  if (timer) clearTimeout(timer)
  latest++
})
</script>

<template>
  <section class="design-preview" data-tour="designs-preview" data-testid="design-preview">
    <header class="design-preview-head">
      <span class="design-preview-title">Preview</span>
      <Select v-model="ratio" :options="ratios" size="small" class="design-preview-ratio" aria-label="Aspect ratio of the preview" />
    </header>
    <div class="design-preview-stage" :style="stageStyle">
      <PreviewFrame v-if="srcdoc" :html="srcdoc" title="Design preview" class="design-preview-frame" />
      <div v-else class="design-preview-empty">{{ loading ? 'Loading the preview…' : 'No preview yet' }}</div>
    </div>
    <Select
      v-model="sampleId" :options="sampleOptions" optionLabel="label" optionValue="value" size="small" class="design-preview-sample"
      data-testid="design-preview-sample" aria-label="Content shown in the preview" filter
    />
    <p v-if="problem" class="design-preview-problem">{{ problem }}</p>
    <p class="design-preview-note">
      {{ sampleId === GENERIC
        ? 'Made-up sample content, not from your screens.'
        : "Content of this instance, shown with its layout (a view only — nothing is changed)." }}
      Updates as you type; transitions are not shown here.
    </p>
  </section>
</template>

<style scoped>
.design-preview {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  min-width: 0;
}

.design-preview-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
}

.design-preview-title {
  font-weight: 600;
}

.design-preview-ratio {
  width: 7rem;
}

.design-preview-sample {
  width: 100%;
}

.design-preview-stage {
  position: relative;
  border: 1px solid var(--p-content-border-color, #ccc);
  border-radius: 6px;
  overflow: hidden;
  background: #000;
}

.design-preview-frame {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  border: 0;
}

.design-preview-empty {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #bbb;
  font-size: 0.85rem;
}

.design-preview-problem {
  margin: 0;
  color: var(--p-red-500, #ef4444);
  font-size: 0.8rem;
}

.design-preview-note {
  margin: 0;
  font-size: 0.78rem;
  color: var(--p-text-muted-color, #666);
}
</style>
