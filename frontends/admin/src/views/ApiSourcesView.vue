<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import Button from 'primevue/button'
import Card from 'primevue/card'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Tag from 'primevue/tag'
import ToggleSwitch from 'primevue/toggleswitch'
import { useAck, type Ack } from '../composables/useAck'
import { useApiSources } from '../composables/useApiSources'
import { useConfirmAction } from '../composables/useConfirmAction'
import { useRightsStore } from '../stores/rights'
import ApiSourceAddDialog from '../components/apisources/ApiSourceAddDialog.vue'
import ApiSourceCacheDialog from '../components/apisources/ApiSourceCacheDialog.vue'
import ApiSourceEditDialog from '../components/apisources/ApiSourceEditDialog.vue'
import type { ApiSource } from '../components/apisources/types'

// API sources: addresses of JSON APIs that content shows data from (a conference schedule, the weather, departures …).
// The server fetches them in the background and keeps the last good answer; content only ever reads that cache.
// Backend: application/apisources/ and application/admin/apisources/.
const rights = useRightsStore()
const { request } = useAck()
const { confirmDanger } = useConfirmAction()
const { sources, adapters } = useApiSources()
const canManage = computed(() => rights.can('apisources.manage'))

const adapterLabel = (id: string) => adapters.value.find((a) => a.id === id)?.label ?? id

const now = ref(Date.now())
let clock: ReturnType<typeof setInterval>
onMounted(() => { clock = setInterval(() => { now.value = Date.now() }, 1000) })
onUnmounted(() => clearInterval(clock))

const formatNextFetch = (s: ApiSource): string => {
  if (!s.polling_enabled || !s.next_fetch) return '—'
  const diff = Math.floor((new Date(s.next_fetch).getTime() - now.value) / 1000)
  if (diff <= 0) return 'soon'
  const m = Math.floor(diff / 60)
  return m > 0 ? `${m}m ${diff % 60}s` : `${diff}s`
}

const addVisible = ref(false)
const editVisible = ref(false)
const editing = ref<ApiSource | null>(null)
const openEdit = (s: ApiSource) => { editing.value = s; editVisible.value = true }

const setPolling = async (s: ApiSource, enabled: boolean) => {
  const ack = await request('displayhive:admin:apisources:cts:update_source', { id: s.id, polling_enabled: enabled }, { error: 'Update failed' })
  if (!ack) s.polling_enabled = !enabled
}

const fetchNow = (s: ApiSource) =>
  request('displayhive:admin:apisources:cts:fetch_source', { id: s.id }, { success: `Fetching ${s.name} …`, error: 'Could not start the fetch' })

const remove = (s: ApiSource) =>
  confirmDanger({
    message: `Delete "${s.name}"? Its cached data goes with it, and content that shows it will be empty.`,
    header: 'Confirm Delete',
    acceptLabel: 'Delete',
    accept: async () => { await request('displayhive:admin:apisources:cts:delete_source', { id: s.id }, { error: 'Delete failed' }) },
  })

const cacheVisible = ref(false)
const cacheTitle = ref('')
const cacheFetchedAt = ref('')
const cacheContent = ref('')
const viewCache = async (s: ApiSource) => {
  const ack = await request<Ack & { data: unknown; fetched_at: string }>('displayhive:admin:apisources:cts:get_cache', { id: s.id }, { error: 'No cache available' })
  if (!ack) return
  cacheTitle.value = s.name
  cacheFetchedAt.value = ack.fetched_at ? new Date(ack.fetched_at + 'Z').toLocaleString() : '—'
  cacheContent.value = JSON.stringify(ack.data, null, 2)
  cacheVisible.value = true
}
</script>

<template>
  <div v-if="rights.loaded && !rights.can('apisources.page') && !canManage" class="apisources-view">
    <Card>
      <template #content>
        <div class="empty-state"><i class="pi pi-lock"></i><p>You don't have access to the API sources page.</p></div>
      </template>
    </Card>
  </div>
  <div v-else class="apisources-view" data-tour="apisources-page">
    <Card>
      <template #title>
        <div class="card-header">
          <i class="pi pi-link card-header-icon" />
          <span>API sources</span>
          <Button v-if="canManage" data-tour="apisources-add" data-testid="apisource-add" label="Add source" icon="pi pi-plus" size="small" class="add-btn" @click="addVisible = true" />
        </div>
      </template>
      <template #content>
        <p class="intro">
          An API source is the address of a JSON API that content shows data from. DisplayHive fetches it in the background and
          keeps the last good answer, so a screen keeps working when the API is down.
        </p>
        <DataTable :value="sources" striped-rows size="small" data-tour="apisources-table" class="stack-on-phone">
          <template #empty>
            <div class="empty-state empty-state--compact">
              <i class="pi pi-link" />
              <p>No API sources yet. Click "Add source" to get started.</p>
            </div>
          </template>

          <Column header="Name" field="name" />
          <Column header="Kind">
            <template #body="{ data }"><Tag :value="adapterLabel(data.adapter)" severity="secondary" /></template>
          </Column>
          <Column header="Polling" style="width: 80px">
            <template #body="{ data }">
              <ToggleSwitch v-model="data.polling_enabled" :disabled="!canManage" @update:model-value="(v: boolean) => setPolling(data, v)" />
            </template>
          </Column>
          <Column header="Next fetch" style="width: 110px">
            <template #body="{ data }">{{ formatNextFetch(data) }}</template>
          </Column>
          <Column header="" style="width: 30px">
            <template #body="{ data }">
              <i v-if="data.is_valid === true" class="pi pi-check-circle validity valid" v-tooltip.top="'Answers as expected'" />
              <i v-else-if="data.is_valid === false" class="pi pi-times-circle validity invalid" v-tooltip.top="data.last_error || 'Invalid or unreachable'" />
              <i v-else class="pi pi-question-circle validity unknown" v-tooltip.top="'Not yet validated'" />
            </template>
          </Column>
          <Column header="" style="width: 160px">
            <template #body="{ data }">
              <div class="row-actions" data-tour="apisources-row-actions">
                <Button v-if="canManage" icon="pi pi-refresh" size="small" outlined severity="secondary" v-tooltip.top="'Fetch now'" @click="fetchNow(data)" />
                <Button v-if="canManage" icon="pi pi-pencil" size="small" outlined severity="secondary" v-tooltip.top="'Edit'" @click="openEdit(data)" />
                <Button icon="pi pi-eye" size="small" outlined severity="secondary" :disabled="!data.has_cache" v-tooltip.top="'View cached response'" @click="viewCache(data)" />
                <Button v-if="canManage" icon="pi pi-trash" size="small" outlined severity="danger" v-tooltip.top="'Delete'" @click="remove(data)" />
              </div>
            </template>
          </Column>
        </DataTable>
      </template>
    </Card>

    <ApiSourceAddDialog v-model:visible="addVisible" :adapters="adapters" />
    <ApiSourceEditDialog v-model:visible="editVisible" :source="editing" />
    <ApiSourceCacheDialog v-model:visible="cacheVisible" :cache-title="cacheTitle" :cache-fetched-at="cacheFetchedAt" :cache-content="cacheContent" />
  </div>
</template>

<style scoped>
.apisources-view { display: flex; flex-direction: column; gap: 1.25rem; }
.card-header { display: flex; align-items: center; gap: 0.5rem; width: 100%; text-align: left; }
.add-btn { margin-left: auto; }
.intro { margin: 0 0 1rem; color: var(--p-text-muted-color, #6b7280); font-size: 0.9rem; }
.empty-state { display: flex; flex-direction: column; align-items: center; gap: 0.75rem; padding: 2rem; color: var(--p-text-muted-color, #9ca3af); }
.validity { font-size: 1.1rem; }
.validity.valid { color: #22c55e; }
.validity.invalid { color: #ef4444; }
.validity.unknown { color: var(--p-text-muted-color, #94a3b8); }
.row-actions { display: flex; gap: 0.35rem; }
</style>
