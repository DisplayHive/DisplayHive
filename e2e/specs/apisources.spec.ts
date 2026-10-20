/**
 * The API sources page: the addresses of JSON APIs that content shows data from. The server's own fetching is
 * covered by the backend tests (tests/core/test_apisources.py); this checks the page and its tour.
 */

import test, { expect } from './fixtures.js'
import { adminUrl } from './urls.js'
import type { Page } from '@playwright/test'

test.setTimeout(90_000)

async function open(page: Page, backendUrl: string) {
  await page.addInitScript((url: string) => {
    ;(window as any).__DISPLAYHIVE_TEST_BACKEND_URL__ = url
  }, backendUrl)
  await page.goto(`${adminUrl}/apisources`)
  await expect(page.locator('[data-tour="apisources-page"]')).toBeVisible({ timeout: 15_000 })
}

test('the page lists the sources and the add dialog offers the generic kind of API', async ({ page, backendUrl }) => {
  await open(page, backendUrl)
  await expect(page.locator('[data-tour="apisources-table"]')).toBeVisible()
  await page.getByTestId('apisource-add').click()
  await expect(page.locator('[data-tour="apisources-add-fields"]')).toBeVisible()
  await expect(page.getByTestId('apisource-add-confirm')).toBeDisabled()          // name and address are required
  await page.getByTestId('apisource-name').fill('Test')
  await page.getByTestId('apisource-url').fill('https://example.org/data.json')
  await expect(page.getByTestId('apisource-add-confirm')).toBeEnabled()
  await page.locator('[data-tour="apisources-add-cancel"]').click()
  await expect(page.locator('[data-tour="apisources-add-fields"]')).toHaveCount(0)
})

test('the API Sources tour can be completed with "Next" alone, through the dialog, to "Exit Tour"', async ({ page, backendUrl }) => {
  await page.addInitScript((url: string) => {
    ;(window as any).__DISPLAYHIVE_TEST_BACKEND_URL__ = url
  }, backendUrl)
  await page.goto(`${adminUrl}/tour`)
  await page.locator('.tour-card', { hasText: 'API Sources' }).first().getByRole('button', { name: 'Start Tour' }).click()
  const titles: string[] = []
  const next = page.locator('.driver-popover-next-btn')
  for (let i = 0; i < 12; i++) {
    await expect(page.locator('.driver-popover-title')).toBeVisible({ timeout: 15_000 })
    titles.push((await page.locator('.driver-popover-title').innerText()).trim())
    const label = (await next.innerText()).trim()
    await next.click()
    if (label === 'Exit Tour') break
  }
  for (const wanted of ['API sources', 'Kind, name and address', 'Your sources']) expect(titles, wanted).toContain(wanted)
  await expect(page).toHaveURL(/\/tour$/)
})
