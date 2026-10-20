<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useToast } from 'primevue/usetoast'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import DialogTitle from '../ui/DialogTitle.vue'
import { useAck, type Ack } from '../../composables/useAck'
import type { ApiAdapterInfo } from './types'

// "Add API source" dialog. The server fetches the address once and pushes the refreshed list itself.
const props = defineProps<{ adapters: ApiAdapterInfo[] }>()
const visible = defineModel<boolean>('visible', { default: false })

const { request } = useAck()
const toast = useToast()
const name = ref('')
const url = ref('')
const adapter = ref('generic')
const loading = ref(false)

const current = computed(() => props.adapters.find((a) => a.id === adapter.value))

watch(visible, (open) => {
  if (open) {
    name.value = ''
    url.value = ''
    adapter.value = 'generic'
  }
})

async function add() {
  if (!name.value.trim() || !url.value.trim()) return
  loading.value = true
  try {
    const ack = await request<Ack & { is_valid?: boolean }>(
      'displayhive:admin:apisources:cts:add_source',
      { name: name.value.trim(), url: url.value.trim(), adapter: adapter.value },
      { error: 'Failed to add the source' },
    )
    if (!ack) return
    visible.value = false
    if (ack.is_valid) toast.add({ severity: 'success', summary: 'Added', detail: 'The address answered as expected', life: 3000 })
    else toast.add({ severity: 'warn', summary: 'Added', detail: 'Saved, but the address did not answer as expected', life: 5000 })
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <Dialog v-model:visible="visible" modal :style="{ width: '480px' }">
    <template #header>
      <DialogTitle icon="pi-link" title="Add API source" />
    </template>
    <div class="edit-form" data-tour="apisources-add-fields">
      <div class="field">
        <label>Kind of API</label>
        <Select v-model="adapter" :options="adapters" option-label="label" option-value="id" class="w-full" data-testid="apisource-adapter" />
        <small v-if="current?.description" class="hint">{{ current.description }}</small>
      </div>
      <div class="field">
        <label>Name</label>
        <InputText v-model="name" placeholder="e.g. Main conference" class="w-full" autofocus data-testid="apisource-name" />
      </div>
      <div class="field">
        <label>Address</label>
        <InputText v-model="url" :placeholder="current?.url_example || 'https://…'" class="w-full" data-testid="apisource-url" @keydown.enter="add" />
        <small class="hint">The address is fetched immediately — it must answer with JSON that fits the kind of API.</small>
      </div>
    </div>
    <template #footer>
      <Button data-tour="apisources-add-cancel" label="Cancel" severity="secondary" outlined @click="visible = false" />
      <Button label="Add & Validate" icon="pi pi-plus" :loading="loading" :disabled="!name.trim() || !url.trim()" data-testid="apisource-add-confirm" @click="add" />
    </template>
  </Dialog>
</template>

<style scoped>
.edit-form { display: flex; flex-direction: column; gap: 1rem; padding-top: 0.5rem; }
.field { display: flex; flex-direction: column; gap: 0.35rem; }
.field label { font-size: 0.875rem; font-weight: 600; color: var(--p-text-muted-color, #6b7280); }
.hint { font-size: 0.78rem; color: var(--p-text-muted-color, #9ca3af); }
</style>
