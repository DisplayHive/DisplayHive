import type { TourDefinition } from '@/tour/types'

export const pretalxTour: TourDefinition = {
  id: 'pretalx',
  title: 'Pretalx',
  description: 'Set the wording and times a Pretalx conference schedule is shown with.',
  icon: 'pi pi-calendar',
  category: 'admin',
  steps: [
    {
      route: '/pretalx',
      selector: '[data-tour="pretalx-page"]',
      title: 'Pretalx',
      description:
        'An optional integration for conferences using Pretalx. The schedule addresses live on the API Sources page; here you set how the schedule reads on screen.',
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
