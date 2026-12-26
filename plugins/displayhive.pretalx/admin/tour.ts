import type { TourDefinition } from '@/tour/types'

export const pretalxTour: TourDefinition = {
  id: 'pretalx',
  title: 'Conference Schedule',
  description: 'Set the wording and times a conference schedule is shown with.',
  icon: 'pi pi-calendar',
  category: 'admin',
  steps: [
    {
      route: '/pretalx',
      selector: '[data-tour="pretalx-page"]',
      title: 'Conference Schedule',
      description:
        'An optional integration for conferences: it reads schedules from Pretalx or the CCC Hub. The schedule addresses live on the API Sources page; here you set how the schedule reads on screen.',
      side: 'bottom',
    },
    {
      selector: '[data-tour="pretalx-texts-fields"]',
      title: 'Default texts',
      description: 'Fallback wording shown when no session is running, or when the API data looks invalid — content can still override these per-field.',
      side: 'bottom',
    },
    {
      selector: '[data-tour="pretalx-datetime-fields"]',
      title: 'Date / time defaults',
      description:
        'The display time format (with a live preview and token reference), end-of-day cutoff, and an optional simulated date/time for previewing how content will look at a specific moment.',
      side: 'top',
    },
  ],
}
