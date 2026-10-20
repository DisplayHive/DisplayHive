/**
 * The Settings page: a list of sections at the left, the open one next to it (like the Design editor). The open
 * section is in the address, so a link points at it; the tour opens the sections itself.
 */

import test, { expect } from './fixtures.js'
import { adminUrl } from './urls.js'
import type { Page } from '@playwright/test'

test.setTimeout(90_000)

async function open(page: Page, backendUrl: string, path = '/settings') {
  await page.addInitScript((url: string) => {
    ;(window as any).__DISPLAYHIVE_TEST_BACKEND_URL__ = url
  }, backendUrl)
  await page.goto(`${adminUrl}${path}`)
  await expect(page.getByTestId('settings-page')).toBeVisible({ timeout: 15_000 })
}

test('General is open first, one section at a time, and the address follows', async ({ page, backendUrl }) => {
  await open(page, backendUrl)
  const nav = page.locator('.settings-nav')
  await expect(nav.getByTestId('settings-section-general')).toHaveAttribute('aria-current', 'true')
  await expect(page.locator('[data-tour="settings-welcome-fields"]')).toBeVisible({ timeout: 10_000 })
  await expect(page.locator('[data-tour="settings-screenlog-fields"]')).toHaveCount(0)      // another section: not on the page

  await nav.getByTestId('settings-section-screens').click()
  await expect(page).toHaveURL(/section=screens/)
  await expect(page.locator('[data-tour="settings-timezone-field"]')).toBeVisible({ timeout: 10_000 })
  await expect(page.locator('[data-tour="settings-screenlog-fields"]')).toBeVisible()
  await expect(page.locator('[data-tour="settings-welcome-fields"]')).toHaveCount(0)

  await nav.getByTestId('settings-section-security').click()
  await expect(page).toHaveURL(/section=security/)
  await expect(page.locator('.settings-pane-head h2')).toContainText('Security')
})

test('a link opens the section it names, and an unknown one falls back to General', async ({ page, backendUrl }) => {
  await open(page, backendUrl, '/settings?section=icons')
  await expect(page.locator('.settings-nav').getByTestId('settings-section-icons')).toHaveAttribute('aria-current', 'true')
  await expect(page.getByTestId('icon-lib-table')).toBeVisible({ timeout: 10_000 })

  await open(page, backendUrl, '/settings?section=nonsense')
  await expect(page.locator('.settings-nav').getByTestId('settings-section-general')).toHaveAttribute('aria-current', 'true')
})

test('the Settings tour can be completed with "Next" alone, through the sections, to "Exit Tour"', async ({ page, backendUrl }) => {
  await page.addInitScript((url: string) => {
    ;(window as any).__DISPLAYHIVE_TEST_BACKEND_URL__ = url
  }, backendUrl)
  await page.goto(`${adminUrl}/tour`)
  await page.locator('.tour-card', { hasText: 'Settings' }).first().getByRole('button', { name: 'Start Tour' }).click()
  const titles: string[] = []
  const next = page.locator('.driver-popover-next-btn')
  for (let i = 0; i < 30; i++) {
    await expect(page.locator('.driver-popover-title')).toBeVisible({ timeout: 15_000 })
    titles.push((await page.locator('.driver-popover-title').innerText()).trim())
    const label = (await next.innerText()).trim()
    await next.click()
    if (label === 'Exit Tour') break
  }
  for (const wanted of ['Sections', 'Welcome message', 'Content editor preview size', 'Timezone']) expect(titles, wanted).toContain(wanted)
  await expect(page).toHaveURL(/\/tour$/)
})
