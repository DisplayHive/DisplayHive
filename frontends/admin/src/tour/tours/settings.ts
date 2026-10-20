import { nextTick } from 'vue'
import type { TourDefinition } from '../types'

// The page shows one section at a time. Clicking the entry of the one already open does nothing, so every step that
// needs a section opens it itself, whichever way the person got here ("Next", or the real entries).
const openSection = (id: 'general' | 'screens') => async () => {
  document.querySelector<HTMLElement>(`[data-tour="settings-nav-${id}"]`)?.click()
  await nextTick()
}

export const settingsTour: TourDefinition = {
  id: 'settings',
  title: 'Settings',
  description: 'The first things to configure on a new instance: branding, visibility, and time.',
  icon: 'pi pi-cog',
  category: 'admin',
  steps: [
    {
      route: '/settings',
      selector: '[data-tour="settings-page"]',
      title: 'Settings',
      description: 'System-wide settings, split into sections and, inside them, independent cards — each card has its own Save.',
      side: 'bottom',
    },
    {
      selector: '[data-tour="settings-nav"]',
      title: 'Sections',
      description: 'General, time and screens, icon libraries, sign-in and security: pick one on the left, it opens next to the list.',
      side: 'right',
      before: openSection('general'),
    },
    {
      selector: '[data-tour="settings-welcome-fields"]',
      title: 'Welcome message',
      description: 'The headline and text shown on the Dashboard\'s welcome card — customize it for your organization.',
      side: 'bottom',
      before: openSection('general'),
    },
    {
      selector: '[data-tour="settings-visibility-toggles"]',
      title: 'Hide things you don\'t need',
      description:
        'Each toggle removes one optional piece of UI — community links, the screen footer badge, Demo Mode, or either half of the Guided Tour catalog — without affecting anything else.',
      side: 'top',
    },
    {
      selector: '[data-tour="settings-dashboard-save"]',
      title: 'Save',
      description: 'Each card on this page saves independently — this one only applies the Dashboard fields above.',
      side: 'top',
    },
    {
      selector: '[data-tour="settings-content-preview-fields"]',
      title: 'Content editor preview size',
      description:
        'How much room the live preview takes up on the Content edit page, and in a content row\'s expanded view in the Content list.',
      side: 'bottom',
      before: openSection('general'),
    },
    {
      selector: '[data-tour="settings-content-save"]',
      title: 'Save',
      description: 'Takes effect immediately, even for anyone with the Content edit page already open.',
      side: 'top',
    },
    {
      selector: '[data-tour="settings-timezone-field"]',
      title: 'Timezone',
      description:
        'DisplayHive Time above updates live as you pick a timezone — compare it against Server time before saving to make sure you picked the right one.',
      side: 'bottom',
      before: openSection('screens'),
    },
    {
      selector: '[data-tour="settings-time-save"]',
      title: 'Save',
      description: 'Scheduling across the whole instance (content start/end dates, durations) is interpreted in this timezone.',
      side: 'top',
      before: openSection('screens'),
    },
  ],
}
