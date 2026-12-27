<script setup lang="ts">
import { useFieldContext } from '@/composables/fields/useFieldContext'
import FieldSlot from '@/components/fields/FieldSlot.vue'
import Checkbox from 'primevue/checkbox'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'

// The address of a stream, what kind it is, how it fills the container and whether it may be heard.
const f = useFieldContext()

const TYPES = [
  { label: 'Automatic (by the address)', value: 'auto' },
  { label: 'HLS (.m3u8)', value: 'hls' },
  { label: 'DASH (.mpd)', value: 'dash' },
  { label: 'Video file (MP4, WebM)', value: 'file' },
]
const FITS = [
  { label: 'Show the whole picture', value: 'contain' },
  { label: 'Fill the container (crop)', value: 'cover' },
  { label: 'Stretch', value: 'fill' },
]
</script>

<template>
  <div class="stream-field-wrapper">
    <FieldSlot :field-key="f.name">
      <InputText
        :id="`field-${f.name}`"
        :modelValue="String(f.get(f.name))"
        @update:modelValue="(v: string | undefined) => f.set(f.name, v ?? '')"
        type="url"
        placeholder="https://example.org/live/stream.m3u8"
        :disabled="f.isLocked(f.name)"
        class="w-full"
      />
    </FieldSlot>
    <FieldSlot :field-key="`${f.name}__type`">
      <Select
        :modelValue="String(f.get(`${f.name}__type`) || 'auto')"
        @update:modelValue="(v: string) => f.set(`${f.name}__type`, v)"
        :options="TYPES" optionLabel="label" optionValue="value"
        aria-label="Kind of stream"
        :disabled="f.isLocked(`${f.name}__type`)"
        class="w-full"
      />
    </FieldSlot>
    <FieldSlot :field-key="`${f.name}__fit`">
      <Select
        :modelValue="String(f.get(`${f.name}__fit`) || 'contain')"
        @update:modelValue="(v: string) => f.set(`${f.name}__fit`, v)"
        :options="FITS" optionLabel="label" optionValue="value"
        aria-label="Picture"
        :disabled="f.isLocked(`${f.name}__fit`)"
        class="w-full"
      />
    </FieldSlot>
    <FieldSlot :field-key="`${f.name}__sound`">
      <div class="stream-sound">
        <Checkbox
          :inputId="`field-${f.name}-sound`"
          :binary="true"
          :modelValue="!!f.get(`${f.name}__sound`)"
          @update:modelValue="(v: boolean) => f.set(`${f.name}__sound`, v)"
          :disabled="f.isLocked(`${f.name}__sound`)"
        />
        <label :for="`field-${f.name}-sound`">Sound on</label>
      </div>
    </FieldSlot>
    <small class="stream-hint">
      The screen loads the stream itself: the server of the stream must allow that (CORS). RTSP and RTMP do not play in
      a browser. With sound, the screen's browser must allow autoplay with sound, otherwise the stream plays muted.
    </small>
  </div>
</template>

<style scoped>
.stream-field-wrapper {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  width: 100%;
}

.stream-sound {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.stream-hint {
  font-size: 0.78rem;
  color: var(--p-text-muted-color, #64748b);
}
</style>
