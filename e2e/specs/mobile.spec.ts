/**
 * The admin on a phone (390 x 844): no page is wider than the screen, the top bar is two short rows and the
 * menu opens over the page. The long security explanation starts folded (it is a <details> on a phone).
 */

import test, { expect } from './fixtures.js'
import { adminUrl } from './urls.js'

test.use({ viewport: { width: 390, height: 844 } }) // (Firefox has no isMobile: the width is what the layout reacts to)
test.setTimeout(120_000)

const PAGES = [
  '', '/content', '/screens', '/devices', '/designs', '/layouts', '/media', '/users', '/settings', '/logger',
  '/contenttypes', '/matrix', '/plugins', '/apisources', '/account', '/screengroups', '/alerting', '/importexport', '/rights',
  '/layouts/new', '/content/new', '/tour', '/demo',
]

async function open(page: import('@playwright/test').Page, backendUrl: string, path: string) {
  await page.addInitScript((url: string) => {
    ;(window as any).__DISPLAYHIVE_TEST_BACKEND_URL__ = url
  }, backendUrl)
  await page.goto(`${adminUrl}${path}`)
  await expect(page.locator('.app-header')).toBeVisible({ timeout: 15_000 })
  await page.waitForTimeout(1500)
}

test('no page is wider than a phone', async ({ page, backendUrl }) => {
  const wide: string[] = []
  for (const path of PAGES) {
    await open(page, backendUrl, path)
    const widths = await page.evaluate(() => ({ scroll: document.documentElement.scrollWidth, client: document.documentElement.clientWidth }))
    if (widths.scroll > widths.client + 1) wide.push(`${path || '/'}: ${widths.scroll} > ${widths.client}`)
  }
  expect(wide).toEqual([])
})

test('the top bar is two short rows with every control a finger can hit', async ({ page, backendUrl }) => {
  await open(page, backendUrl, '')
  const header = page.locator('.app-header')
  expect((await header.boundingBox())!.height).toBeLessThan(110)
  for (const id of ['palette-button', 'theme-toggle-button', 'logout-button', 'current-username']) {
    const box = (await page.getByTestId(id).boundingBox())!
    expect(box.width, id).toBeGreaterThanOrEqual(36)
    expect(box.height, id).toBeGreaterThanOrEqual(36)
    expect(box.x + box.width, id).toBeLessThanOrEqual(390)
  }
  // the words are folded away, the icons stay
  await expect(page.locator('.app-header .current-user .header-label')).toBeHidden()
  await expect(page.locator('.app-header .connection-status')).toBeVisible()
})

test('the menu opens over the page and a page can be reached from it', async ({ page, backendUrl }) => {
  await open(page, backendUrl, '')
  await page.locator('.app-header .p-menubar-button').click()
  const list = page.locator('.app-header .p-menubar-root-list')
  await expect(list).toBeVisible()
  const box = (await list.boundingBox())!
  expect(box.width).toBeGreaterThan(300) // the whole width, not a sliver under the button
  expect(box.x).toBeLessThan(10)
  // the entries are readable (white on the dark list) and a group unfolds inside the list
  const first = list.locator('.p-menubar-item-label').first()
  await expect(first).toBeVisible()
  expect(await first.evaluate((el) => getComputedStyle(el).color)).toBe('rgb(255, 255, 255)')
  await list.locator('.p-menubar-item-link').filter({ hasText: 'Content' }).first().click()
  const inner = list.locator('.p-menubar-submenu').first()
  await expect(inner).toBeVisible()
  expect(await inner.evaluate((el) => getComputedStyle(el).position)).toBe('static')
})

test('the security explanation starts folded on a phone and opens on a tap', async ({ page, backendUrl }) => {
  await open(page, backendUrl, '')
  const critical = page.getByTestId('security-critical')
  if ((await critical.count()) === 0) test.skip(true, 'this instance has no critical security warning')
  const details = critical.locator('details')
  await expect(details).not.toHaveAttribute('open', '')
  expect((await critical.boundingBox())!.height).toBeLessThan(80)
  await critical.locator('summary').click()
  await expect(details).toHaveAttribute('open', '')
})

test('tables are cards on a phone: a heading, labelled lines, the actions, no sideways scrolling', async ({ page, backendUrl }) => {
  await open(page, backendUrl, '/users')
  const row = page.locator('.p-datatable.stack-on-phone tbody > tr').first()
  await expect(row).toBeVisible({ timeout: 15_000 })
  expect(await row.evaluate((el) => getComputedStyle(el).display)).toBe('block')            // a card, not a table row
  await expect(page.locator('.p-datatable.stack-on-phone thead').first()).toBeHidden()
  const title = row.locator('td[data-card-title]')
  await expect(title).toHaveText('admin')                                                    // the username is the heading
  await expect(row.locator('td[data-label="Active"]')).toBeVisible()                         // the other cells carry their column's name
  const wrapper = page.locator('.p-datatable.stack-on-phone .p-datatable-table-container').first()
  const sizes = await wrapper.evaluate((el) => ({ scroll: el.scrollWidth, client: el.clientWidth }))
  expect(sizes.scroll).toBeLessThanOrEqual(sizes.client + 1)                                 // nothing to scroll inside the table either
})

test('a dialog is a sheet from the bottom: the whole width, buttons in reach', async ({ page, backendUrl }) => {
  await open(page, backendUrl, '/designs')
  await page.getByRole('button', { name: /New Design/i }).first().click()
  const dialog = page.locator('.p-dialog').first()
  await expect(dialog).toBeVisible()
  await expect.poll(async () => (await dialog.boundingBox())!.x, { timeout: 5_000 }).toBeLessThanOrEqual(1) // (it grows in: wait for it)
  const box = (await dialog.boundingBox())!
  expect(box.width).toBeGreaterThanOrEqual(388)
  expect(box.y + box.height).toBeGreaterThanOrEqual(840)                                      // sits on the bottom edge
  expect(box.height).toBeLessThanOrEqual(844 * 0.93)                                          // never the whole screen
  await expect(dialog.getByRole('button', { name: 'Save' })).toBeVisible()                   // the footer is in view without scrolling
})
