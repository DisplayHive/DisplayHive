import type { TourDefinition } from '../types'

// If the person clicked "Next" instead of Cancel/Add, the Add dialog is still open — but the table underneath (the
// next step's target) is already mounted regardless of the dialog, so waitForElement would find it immediately and
// highlight it *behind* the still-open dialog instead of skipping. Clicking Cancel closes it exactly like a real
// dismissal would. No-op if the dialog is already closed.
const closeAddDialogIfStillOpen = () => {
  document.querySelector<HTMLElement>('[data-tour="apisources-add-cancel"]')?.click()
}

// The Add dialog only exists once the "Add source" button was really clicked; with "Next" alone it never opens and the
// steps inside it would be skipped. Clicking the button here opens it every time (opening an open dialog changes nothing).
const ensureAddDialogOpen = () => {
  document.querySelector<HTMLElement>('[data-tour="apisources-add"]')?.click()
}

export const apiSourcesTour: TourDefinition = {
  id: 'apisources',
  title: 'API Sources',
  description: 'Register the JSON APIs that content shows data from (a schedule, the weather, departures) and see what they last answered.',
  icon: 'pi pi-link',
  category: 'admin',
  steps: [
    {
      route: '/apisources',
      selector: '[data-tour="apisources-page"]',
      title: 'API sources',
      description:
        'Content that shows live data (a conference schedule, later weather or departures) reads it from an API source. DisplayHive fetches the address in the background and keeps the last good answer, so a screen keeps working when the API is down.',
      side: 'bottom',
    },
    {
      route: '/apisources',
      selector: '[data-tour="apisources-add"]',
      title: 'Add a source',
      description: 'Register an address here: pick the kind of API, give it a name and the address.',
      side: 'bottom',
      advanceOnClick: true,
    },
    {
      selector: '[data-tour="apisources-add-fields"]',
      before: ensureAddDialogOpen,
      title: 'Kind, name and address',
      description: 'The kind decides how the answer is checked. The address is fetched immediately and must answer with JSON that fits.',
      side: 'bottom',
    },
    {
      selector: '[data-tour="apisources-add-cancel"]',
      title: 'Add & Validate',
      description: 'Cancel discards without adding anything.',
      side: 'top',
    },
    {
      route: '/apisources',
      selector: '[data-tour="apisources-table"]',
      title: 'Your sources',
      description: 'Each row shows its kind, whether polling is on, when it fetches next, and whether the last answer was as expected.',
      side: 'top',
      before: closeAddDialogIfStillOpen,
    },
  ],
}
