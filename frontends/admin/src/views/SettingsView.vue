<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useSocket } from '../composables/useSocket'
import { useRightsStore } from '../stores/rights'

import Card from 'primevue/card'
import SectionNav, { type SectionNavItem } from '../components/ui/SectionNav.vue'
import SettingsDashboardCard from '../components/settings/SettingsDashboardCard.vue'
import SettingsContentEditorCard from '../components/settings/SettingsContentEditorCard.vue'
import SettingsTimeCard from '../components/settings/SettingsTimeCard.vue'
import SettingsScreensCard from '../components/settings/SettingsScreensCard.vue'
import LoginProvidersCard from '../components/settings/LoginProvidersCard.vue'
import IconLibrariesCard from '../components/settings/IconLibrariesCard.vue'
import OutboundPolicyCard from '../components/settings/OutboundPolicyCard.vue'
import type { SystemSettings } from '../components/settings/types'

const { on, off, emit } = useSocket()
const rightsStore = useRightsStore()
const route = useRoute()
const router = useRouter()

const canEdit = computed(() => rightsStore.can('settings.edit'))

const loading = ref(true)
const settings = ref<SystemSettings>({})
const serverTime = ref<string | null>(null)
const serverTimeReceivedAt = ref(0)
// The timezone being edited in the Time card (the Screens card shows it too).
const selectedTimezone = ref('UTC')

const handleSettings = (data: { system_settings?: SystemSettings; server_time?: string }) => {
  loading.value = false
  settings.value = data?.system_settings || {}
  if (data?.server_time) {
    serverTime.value = data.server_time
    serverTimeReceivedAt.value = Date.now()
  }
  selectedTimezone.value = settings.value.timezone ?? 'UTC'
}

// The page is split into sections, one on screen at a time (as in the Design editor). The open one is in the address
// (`/settings?section=icons`), so a link or the tour can point at it and a reload stays where it was. Switching sections replaces the
// address instead of adding to the history: Back leaves the page, as it does from any other.
interface SettingsSection extends SectionNavItem {
  title: string
  description: string
}

const sections = computed<SettingsSection[]>(() => [
  {
    id: 'general', label: 'General', icon: 'pi pi-sliders-h', hint: 'Dashboard, editor',
    title: 'General', description: 'What people see on the Dashboard, and how the content editor behaves.',
  },
  {
    id: 'screens', label: 'Time & screens', icon: 'pi pi-clock', hint: 'Time zone, status, log',
    title: 'Time and screens', description: 'The time zone everything is scheduled in, and what screens show, report and keep.',
  },
  {
    id: 'icons', label: 'Icons', icon: 'pi pi-image', hint: 'Icon libraries',
    title: 'Icon libraries', description: 'The icon sets content can use: install the ones you want, or add your own.',
  },
  ...(rightsStore.can('authproviders.manage')
    ? [{
        id: 'signin', label: 'Sign-in', icon: 'pi pi-key', hint: 'Single sign-on',
        title: 'Sign-in', description: 'Let people log in with an account from your identity provider.',
      }]
    : []),
  {
    id: 'security', label: 'Security', icon: 'pi pi-shield', hint: 'Outgoing requests',
    title: 'Security', description: 'What the server is allowed to reach on its own.',
  },
])

const active = computed<string>({
  get: () => {
    const wanted = String(route.query.section ?? '')
    return sections.value.some((s) => s.id === wanted) ? wanted : 'general'
  },
  set: (id) => {
    void router.replace({ query: { ...route.query, section: id } })
  },
})
const current = computed(() => sections.value.find((s) => s.id === active.value) ?? sections.value[0])

onMounted(() => {
  on('displayhive:admin:stc:admin_settings', handleSettings)
  emit('displayhive:admin:cts:get_admin_settings')
})

onUnmounted(() => {
  off('displayhive:admin:stc:admin_settings', handleSettings)
})
</script>

<template>
  <div v-if="rightsStore.loaded && !rightsStore.can('settings.page')" class="settings-view">
    <Card>
      <template #content>
        <div class="empty-state">
          <i class="pi pi-lock"></i>
          <p>You don't have access to the Settings page.</p>
        </div>
      </template>
    </Card>
  </div>
  <div v-else data-tour="settings-page" class="settings-page" data-testid="settings-page">
    <SectionNav
      v-model="active"
      class="settings-nav"
      :sections="sections"
      label="Settings sections"
      tour-prefix="settings-nav"
      test-prefix="settings-section"
      data-tour="settings-nav"
    />

    <div class="settings-pane">
      <header class="settings-pane-head">
        <h2><i :class="current.icon" aria-hidden="true"></i> {{ current.title }}</h2>
        <p>{{ current.description }}</p>
      </header>

      <div v-if="loading" class="loading-state">
        <i class="pi pi-spin pi-spinner"></i>
        <p>Loading settings…</p>
      </div>

      <template v-else>
        <template v-if="active === 'general'">
          <SettingsDashboardCard :settings="settings" :can-edit="canEdit" />
          <SettingsContentEditorCard :settings="settings" :can-edit="canEdit" />
        </template>

        <template v-else-if="active === 'screens'">
          <SettingsTimeCard
            v-model:timezone="selectedTimezone"
            :can-edit="canEdit"
            :server-time="serverTime"
            :server-time-received-at="serverTimeReceivedAt"
          />
          <SettingsScreensCard :settings="settings" :can-edit="canEdit" :timezone="selectedTimezone" />
        </template>

        <IconLibrariesCard v-else-if="active === 'icons'" />

        <LoginProvidersCard v-else-if="active === 'signin'" />

        <OutboundPolicyCard v-else-if="active === 'security'" />
      </template>
    </div>
  </div>
</template>

<style scoped>
.settings-view {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
  max-width: 640px;
}

/* A list of sections at the left, the section on screen next to it (the same arrangement as the Design editor). */
.settings-page {
  display: grid;
  grid-template-columns: 12.5rem minmax(0, 1fr);
  gap: 1.5rem;
  align-items: start;
}

.settings-nav {
  position: sticky;
  top: 1rem;
}

.settings-pane {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
  max-width: 760px;
  min-width: 0;
}

.settings-pane-head h2 {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  margin: 0;
  font-size: 1.35rem;
  font-weight: 600;
}

.settings-pane-head h2 .pi {
  color: var(--p-primary-color, #10b981);
}

.settings-pane-head p {
  margin: 0.25rem 0 0;
  color: var(--p-text-muted-color, #6b7280);
  font-size: 0.9rem;
}

.loading-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.75rem;
  padding: 3rem;
  color: var(--p-text-muted-color, #9ca3af);
}

/* Narrow windows: the sections become a row on top. */
@media (max-width: 900px) {
  .settings-page {
    grid-template-columns: minmax(0, 1fr);
    gap: 1rem;
  }

  .settings-nav {
    position: static;
    flex-direction: row;
    overflow-x: auto;
    overflow-y: visible;
  }

  .settings-nav :deep(.section-nav-item) {
    width: auto;
    flex: 0 0 auto;
  }

  .settings-nav :deep(.section-nav-hint) {
    display: none;
  }
}
</style>
