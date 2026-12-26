<script setup lang="ts">
import { useFieldContext } from '@/composables/fields/useFieldContext'
import { useApiSources } from '@/composables/useApiSources'
import FieldSlot from '@/components/fields/FieldSlot.vue'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'

// The stop is an API source of the kind "transitous" (managed on the API Sources page); the field only picks one
// and says how many departures to show.
const f = useFieldContext()
const { sources } = useApiSources('transitous', { quiet: true })
</script>

<template>
  <div class="departures-field-wrapper">
    <FieldSlot :field-key="f.name">
      <div class="departures-subfield">
        <label :for="`field-${f.name}`">Stop</label>
        <Select
          :id="`field-${f.name}`"
          :modelValue="String(f.get(f.name) || '')"
          @update:modelValue="(v: string) => f.set(f.name, v ?? '')"
          :options="sources.map(s => ({ label: s.name + (s.has_cache ? '' : ' ⚠ no cache'), value: String(s.id) }))"
          optionLabel="label"
          optionValue="value"
          placeholder="— select a Transitous stop —"
          emptyMessage="No Transitous source yet — add one on the API Sources page"
          :disabled="f.isLocked(f.name)"
          class="w-full"
        />
      </div>
    </FieldSlot>
    <FieldSlot :field-key="`${f.name}__linecount`">
      <div class="departures-subfield">
        <label :for="`field-${f.name}-linecount`">Number of departures</label>
        <InputNumber
          :inputId="`field-${f.name}-linecount`"
          :modelValue="Number(f.get(`${f.name}__linecount`) ?? 8)"
          @update:modelValue="(v: number | null) => f.set(`${f.name}__linecount`, v ?? 8)"
          :min="1" :max="50" showButtons
          :disabled="f.isLocked(`${f.name}__linecount`)"
          style="width: 160px"
        />
      </div>
    </FieldSlot>
    <FieldSlot :field-key="`${f.name}__empty_text`">
      <div class="departures-subfield">
        <label :for="`field-${f.name}-empty`">Text when nothing departs</label>
        <InputText
          :id="`field-${f.name}-empty`"
          :modelValue="String(f.get(`${f.name}__empty_text`) || '')"
          @update:modelValue="(v: string | undefined) => f.set(`${f.name}__empty_text`, v ?? '')"
          placeholder="Optional"
          :disabled="f.isLocked(`${f.name}__empty_text`)"
          class="w-full"
        />
      </div>
    </FieldSlot>
  </div>
</template>

<style scoped>
.departures-field-wrapper {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.departures-subfield {
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
}

.departures-subfield label {
  font-size: 0.875rem;
  color: var(--p-text-color, #334155);
}
</style>
