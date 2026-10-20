<script setup lang="ts">
import { ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import InputNumber from 'primevue/inputnumber'
import DialogTitle from '../ui/DialogTitle.vue'
import { useAck } from '../../composables/useAck'
import type { ApiSource } from './types'

// "Edit API source" dialog: name and polling interval (the address itself is fixed after creation).
const props = defineProps<{ source: ApiSource | null }>()
const visible = defineModel<boolean>('visible', { default: false })

const { request } = useAck()
const name = ref('')
const url = ref('')
const interval = ref(300)
const loading = ref(false)

watch(visible, (open) => {
  if (open && props.source) {
    name.value = props.source.name
    url.value = props.source.url
    interval.value = props.source.polling_interval
  }
})

async function save() {
  if (!props.source || !name.value.trim()) return
  loading.value = true
  try {
    const ack = await request('displayhive:admin:apisources:cts:update_source',
      { id: props.source.id, name: name.value.trim(), polling_interval: interval.value },
      { success: 'Source updated', error: 'Update failed' })
    if (ack) visible.value = false
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <Dialog v-model:visible="visible" modal :style="{ width: '480px' }">
    <template #header>
      <DialogTitle icon="pi-link" title="Edit API source" />
    </template>
    <div class="edit-form">
      <div class="field">
        <label>Name</label>
        <InputText v-model="name" class="w-full" autofocus />
      </div>
      <div class="field">
        <label>Address</label>
        <InputText v-model="url" class="w-full" disabled />
        <small class="hint">The address cannot be changed. Delete and add the source again to use a different one.</small>
      </div>
      <div class="field">
        <label>Polling interval (seconds)</label>
        <InputNumber v-model="interval" :min="30" :max="86400" class="w-full" />
      </div>
    </div>
    <template #footer>
      <Button label="Cancel" severity="secondary" outlined @click="visible = false" />
      <Button label="Save" icon="pi pi-check" :loading="loading" :disabled="!name.trim()" @click="save" />
    </template>
  </Dialog>
</template>

<style scoped>
.edit-form { display: flex; flex-direction: column; gap: 1rem; padding-top: 0.5rem; }
.field { display: flex; flex-direction: column; gap: 0.35rem; }
.field label { font-size: 0.875rem; font-weight: 600; color: var(--p-text-muted-color, #6b7280); }
.hint { font-size: 0.78rem; color: var(--p-text-muted-color, #9ca3af); }
</style>
