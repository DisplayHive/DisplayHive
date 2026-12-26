<script setup lang="ts">
import PretalxTextsCard from './components/PretalxTextsCard.vue'
import PretalxDateTimeCard from './components/PretalxDateTimeCard.vue'
import type { PretalxSettings } from './components/types'
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useSocket } from '@/composables/useSocket'
import { usePluginSocket } from '@/composables/usePluginSocket'
import { PLUGIN_ID } from './pluginId'
import { useRightsStore } from '@/stores/rights'
import Card from 'primevue/card'
import Message from 'primevue/message'

// The Pretalx page: the wording and times the schedule is shown with. The schedule addresses themselves are API
// sources of the core ("API Sources" page); a Pretalx schedule is one of the kind "Pretalx schedule".
const { on, off, emit } = useSocket()
const { rawCall, onPush, offPush } = usePluginSocket(PLUGIN_ID)
const rightsStore = useRightsStore()
const canManage = computed(() => rightsStore.can('displayhive.pretalx.manage'))

const now = ref(Date.now())
let clockTimer: ReturnType<typeof setInterval>

const pretalxSettings = ref<PretalxSettings>({})
const previewTimezone = ref('UTC')

const handlePretalxSettings = (data: { settings?: PretalxSettings }) => {
  pretalxSettings.value = data?.settings || {}
}

const handleAdminSettingsForTimezone = (data: { system_settings?: { timezone?: string } }) => {
  const tz = data?.system_settings?.timezone
  if (tz) previewTimezone.value = tz
}

onMounted(async () => {
  onPush('settings', handlePretalxSettings)
  on('displayhive:admin:stc:admin_settings', handleAdminSettingsForTimezone)
  emit('displayhive:admin:cts:get_admin_settings')
  handlePretalxSettings(await rawCall<{ settings?: PretalxSettings }>('get_settings'))
  clockTimer = setInterval(() => { now.value = Date.now() }, 1000)
})

onUnmounted(() => {
  offPush('settings', handlePretalxSettings)
  off('displayhive:admin:stc:admin_settings', handleAdminSettingsForTimezone)
  clearInterval(clockTimer)
})
</script>

<template>
  <div v-if="rightsStore.loaded && !rightsStore.can('displayhive.pretalx.page')" class="pretalx-view">
    <Card>
      <template #content>
        <div class="empty-state">
          <i class="pi pi-lock"></i>
          <p>You don't have access to the Conference Schedule page.</p>
        </div>
      </template>
    </Card>
  </div>
  <div v-else data-tour="pretalx-page" class="pretalx-view">
    <Message severity="info" :closable="false">
      The schedule addresses are managed on the
      <router-link to="/apisources">API Sources</router-link> page — add one of the kind "Conference schedule" there.
    </Message>
    <PretalxTextsCard :settings="pretalxSettings" :can-manage="canManage" />
    <PretalxDateTimeCard :settings="pretalxSettings" :can-manage="canManage" :timezone="previewTimezone" :now="now" />
  </div>
</template>

<style scoped src="./components/shared.css"></style>
<style scoped>
.pretalx-view {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.75rem;
  padding: 2rem;
  color: var(--p-text-muted-color, #9ca3af);
}
</style>
