/**
 * E2E tests for the Designs admin page (/designs).
 *
 * Covered:
 *  1.  "New Design" button opens dialog; fill name + HTML → row appears
 *  2.  Edit dialog renames the design and updates the row
 *  3.  Delete button removes a disposable design after confirmation
 *
 * Strategy:
 *  - Designs are created via the UI dialogs.
 *  - Socket helpers are used only for cleanup to avoid coupling test assertions
 *    to socket internals.
 *  - All tests run serially on the same worker / isolated DB.
 */

import test, { expect } from './fixtures.js'
import { adminUrl } from './urls.js'
import type { Page } from '@playwright/test'

test.describe.configure({ mode: 'serial' })
test.setTimeout(60_000)

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

async function gotoDesigns(page: Page, workerBackendUrl: string) {
  await page.addInitScript((url: string) => {
    ;(window as any).__DISPLAYHIVE_TEST_BACKEND_URL__ = url
  }, workerBackendUrl)
  await page.goto(`${adminUrl}/designs`)
  await expect(page.locator('.p-datatable').first()).toBeVisible({ timeout: 10_000 })
}

/** Delete a design by id via socket. */
async function deleteDesignById(page: Page, id: number): Promise<void> {
  await page.evaluate(
    ({ id }: { id: number }) =>
      new Promise<void>((resolve) => {
        const socket = (window as any).__displayhive_socket__
        if (!socket) { resolve(); return }
        const t = setTimeout(() => resolve(), 8_000)
        socket.once('displayhive:admin:stc:upd_designs', () => {
          clearTimeout(t)
          resolve()
        })
        socket.emit('displayhive:admin:cts:delete_design', { id })
      }),
    { id },
  )
}

// ---------------------------------------------------------------------------
// Suite state
// ---------------------------------------------------------------------------

test.describe('Designs page', () => {
  const designName = `e2e-design-${Math.random().toString(36).slice(2, 8)}`
  const designNameHolder = { current: designName }
  let designId = 0

  // ---------------------------------------------------------------------------
  // 1. Create design via UI
  // ---------------------------------------------------------------------------

  test('"New Design" button opens dialog, fill name + HTML → row appears', async ({
    page,
    backendUrl,
  }) => {
    await gotoDesigns(page, backendUrl)

    await page.getByRole('button', { name: 'New Design' }).click()

    const dialog = page.locator('.p-dialog', { hasText: 'New Design' })
    await expect(dialog).toBeVisible({ timeout: 5_000 })

    await dialog.locator('#design-name').fill(designName)

    await dialog.getByRole('button', { name: 'Save' }).click()
    await expect(dialog).toBeHidden({ timeout: 5_000 })

    const row = page.locator('tr', { hasText: designName })
    await expect(row).toBeVisible({ timeout: 10_000 })

    // Capture the design id
    designId = await page.evaluate(
      ({ name }: { name: string }) =>
        new Promise<number>((resolve) => {
          const socket = (window as any).__displayhive_socket__
          if (!socket) { resolve(0); return }
          const t = setTimeout(() => resolve(0), 8_000)
          socket.once('displayhive:admin:stc:upd_designs', (data: any) => {
            clearTimeout(t)
            const list: any[] = data?.data || []
            const d = list.find((d: any) => d.name === name)
            resolve(d ? Number(d.id) : 0)
          })
          socket.emit('displayhive:admin:cts:get_designs')
        }),
      { name: designName },
    )
  })

  // ---------------------------------------------------------------------------
  // 2. Edit design — rename
  // ---------------------------------------------------------------------------

  test('edit dialog renames the design and updates the row', async ({ page, backendUrl }) => {
    await gotoDesigns(page, backendUrl)

    const row = page.locator('tr', { hasText: designNameHolder.current })
    await expect(row).toBeVisible({ timeout: 10_000 })
    await row.locator('button[title="Edit"]').click()

    const dialog = page.locator('.p-dialog', { hasText: 'Edit Design' })
    await expect(dialog).toBeVisible({ timeout: 5_000 })

    const newName = `${designNameHolder.current}-ren`
    await dialog.locator('#design-name').clear()
    await dialog.locator('#design-name').fill(newName)
    await dialog.getByRole('button', { name: 'Save' }).click()
    await expect(dialog).toBeHidden({ timeout: 5_000 })

    await expect(page.locator('tr', { hasText: newName })).toBeVisible({ timeout: 10_000 })
    designNameHolder.current = newName
  })

  // ---------------------------------------------------------------------------
  // 2b. The editor: sections on the left, a live preview with sample content on the right
  // ---------------------------------------------------------------------------

  test('edit dialog shows one section at a time and a live preview of sample content', async ({ page, backendUrl }) => {
    await gotoDesigns(page, backendUrl)
    const row = page.locator('tr', { hasText: designNameHolder.current })
    await row.locator('button[title="Edit"]').click()
    const dialog = page.locator('.p-dialog', { hasText: 'Edit Design' })
    await expect(dialog).toBeVisible({ timeout: 5_000 })

    const editor = dialog.getByTestId('design-editor')
    await expect(editor.getByTestId('design-section-basics')).toHaveAttribute('aria-current', 'true')
    await expect(dialog.locator('#design-name')).toBeVisible()

    await editor.getByTestId('design-section-look').click()
    await expect(dialog.locator('#design-name')).toBeHidden()
    await expect(dialog.getByText('Backdrop').first()).toBeVisible()
    await editor.getByTestId('design-section-motion').click()
    await expect(dialog.getByTestId('design-transition-type')).toBeVisible()
    await editor.getByTestId('design-section-code').click()
    await expect(dialog.locator('.p-panel', { hasText: 'Custom HTML' }).first()).toBeVisible()

    // The preview is a sandboxed frame showing the design behind made-up content (not the instance's).
    const preview = dialog.getByTestId('design-preview')
    await expect(preview).toBeVisible()
    await expect(preview.frameLocator('iframe').frameLocator('iframe').getByText('Welcome to the Summer Festival')).toBeVisible({ timeout: 15_000 })
    await expect(preview).toContainText('Made-up sample content')
    await dialog.getByRole('button', { name: 'Cancel' }).click()
    await expect(dialog).toBeHidden({ timeout: 5_000 })
  })

  test('editing in the dialog changes the preview at once but the stored design only on Update', async ({ page, backendUrl }) => {
    await gotoDesigns(page, backendUrl)
    const stored = () =>
      page.evaluate(
        (id: number) =>
          new Promise<Record<string, string>>((resolve) => {
            const socket = (window as any).__displayhive_socket__
            const t = setTimeout(() => resolve({}), 8_000)
            socket.once('displayhive:admin:stc:design_global_styles', (m: any) => { clearTimeout(t); resolve(m.data) })
            socket.emit('displayhive:admin:cts:get_design_global_styles', { design_id: id })
          }),
        designId,
      )
    const before = await stored()

    await page.locator('tr', { hasText: designNameHolder.current }).locator('button[title="Edit"]').click()
    const dialog = page.locator('.p-dialog', { hasText: 'Edit Design' })
    await expect(dialog).toBeVisible({ timeout: 5_000 })
    const preview = dialog.getByTestId('design-preview')
    const text = preview.frameLocator('iframe').frameLocator('iframe').locator('.dh-container-sample-text')
    await expect(text).toBeVisible({ timeout: 15_000 })
    const sizeBefore = await text.evaluate((el) => getComputedStyle(el).fontSize)

    // The first number field of Global Styles is the font size (in vh).
    await dialog.getByTestId('design-section-look').click()
    const field = dialog.locator('.p-panel', { hasText: 'Global Styles' }).locator('.p-inputnumber-input').first()
    await field.click()
    await page.keyboard.type('9')
    await page.keyboard.press('Tab')
    await expect.poll(() => text.evaluate((el) => getComputedStyle(el).fontSize), { timeout: 10_000 }).not.toBe(sizeBefore)
    // ...but nothing reached the live system: the stored styles are still the old ones.
    expect(await stored()).toEqual(before)

    await dialog.getByRole('button', { name: 'Update' }).click()
    await expect(page.locator('.p-toast-message').filter({ hasText: /Design updated|Could not/ }).first()).toContainText('Design updated', { timeout: 10_000 })
    await expect.poll(stored, { timeout: 10_000 }).not.toEqual(before)
    await dialog.getByRole('button', { name: 'Cancel' }).click()
    await expect(dialog).toBeHidden({ timeout: 5_000 })
  })

  test('a stored background effect is drawn in its panel at once, not only after a change', async ({ page, backendUrl }) => {
    await gotoDesigns(page, backendUrl)
    // Give the design an effect (what the Effect panel would store).
    await page.evaluate(
      (id: number) =>
        new Promise<void>((resolve) => {
          const socket = (window as any).__displayhive_socket__
          socket.emit('displayhive:admin:cts:update_design', { id, background_effect: 'star-trail', background_effect_settings: '{}' }, () => resolve())
        }),
      designId,
    )
    await page.locator('tr', { hasText: designNameHolder.current }).locator('button[title="Edit"]').click()
    const dialog = page.locator('.p-dialog', { hasText: 'Edit Design' })
    await expect(dialog).toBeVisible({ timeout: 5_000 })
    await dialog.getByTestId('design-section-look').click()
    const box = dialog.locator('.effect-preview-box')
    await expect(box).toBeVisible({ timeout: 10_000 })
    await expect(box.locator('> *').first()).toBeAttached({ timeout: 10_000 }) // the effect's element, drawn without touching anything
    expect(await box.evaluate((el) => (el.firstElementChild as HTMLElement | null)?.tagName.toLowerCase() ?? '')).toMatch(/^bb-/)
    // It is drawn at the size of its box (an effect started while its section was hidden keeps the default 300x150).
    await expect
      .poll(
        () =>
          box.evaluate((el) => {
            const canvas = (el.firstElementChild as any)?.shadowRoot?.querySelector('canvas') as HTMLCanvasElement | null
            return canvas ? Math.abs(canvas.width - el.clientWidth) <= 2 && canvas.height > 150 : false
          }),
        { timeout: 10_000 },
      )
      .toBe(true)
    // The window is made smaller (restored from maximised): the canvas follows the box instead of keeping its old size.
    const widthBefore = await box.evaluate((el) => el.clientWidth)
    await page.setViewportSize({ width: 1000, height: 800 })
    await expect
      .poll(
        () =>
          box.evaluate((el) => {
            const canvas = (el.firstElementChild as any)?.shadowRoot?.querySelector('canvas') as HTMLCanvasElement | null
            return canvas ? Math.abs(canvas.width - el.clientWidth) <= 2 && el.clientWidth > 0 : false
          }),
        { timeout: 10_000 },
      )
      .toBe(true)
    expect(await box.evaluate((el) => el.clientWidth)).not.toBe(widthBefore)
    await dialog.getByRole('button', { name: 'Cancel' }).click()
    await expect(dialog).toBeHidden({ timeout: 5_000 })
  })

  test('the preview can show content of the instance, with "Generic sample content" first', async ({ page, backendUrl }) => {
    await gotoDesigns(page, backendUrl)
    await page.locator('tr', { hasText: designNameHolder.current }).locator('button[title="Edit"]').click()
    const dialog = page.locator('.p-dialog', { hasText: 'Edit Design' })
    await expect(dialog).toBeVisible({ timeout: 5_000 })
    const select = dialog.getByTestId('design-preview-sample')
    await expect(select).toContainText('Generic sample content')
    await select.click()
    await expect(page.getByRole('option').first()).toHaveText('Generic sample content')
    await page.keyboard.press('Escape')
    await dialog.getByRole('button', { name: 'Cancel' }).click()
    await expect(dialog).toBeHidden({ timeout: 5_000 })
  })

  test('the Designs tour can be completed with "Next" alone, through the sections, to "Exit Tour"', async ({ page, backendUrl }) => {
    await page.addInitScript((url: string) => {
      ;(window as any).__DISPLAYHIVE_TEST_BACKEND_URL__ = url
    }, backendUrl)
    await page.goto(`${adminUrl}/tour`)
    await page.locator('.tour-card', { hasText: 'Designs' }).first().getByRole('button', { name: 'Start Tour' }).click()

    const titles: string[] = []
    const next = page.locator('.driver-popover-next-btn')
    for (let i = 0; i < 40; i++) {
      await expect(page.locator('.driver-popover-title')).toBeVisible({ timeout: 10_000 })
      titles.push((await page.locator('.driver-popover-title').innerText()).trim())
      const label = (await next.innerText()).trim()
      await next.click()
      if (label === 'Exit Tour') break
    }
    expect(titles[titles.length - 1]).toBe('Save your changes')
    for (const wanted of ['Sections', 'Live preview', 'Backdrop', 'Transition', 'Custom HTML and CSS']) {
      expect(titles, wanted).toContain(wanted)
    }
    await expect(page).toHaveURL(/\/tour$/)
  })

  // ---------------------------------------------------------------------------
  // 3. Delete a disposable design via UI
  // ---------------------------------------------------------------------------

  test('delete button removes a design after confirmation', async ({ page, backendUrl }) => {
    await gotoDesigns(page, backendUrl)

    // Seed a disposable design via socket to avoid deleting the main one
    const delName = `e2e-design-del-${Math.random().toString(36).slice(2, 8)}`
    await page.evaluate(
      ({ delName }: { delName: string }) =>
        new Promise<void>((resolve) => {
          const socket = (window as any).__displayhive_socket__
          if (!socket) { resolve(); return }
          const t = setTimeout(() => resolve(), 8_000)
          socket.once('displayhive:admin:stc:upd_designs', () => {
            clearTimeout(t)
            resolve()
          })
          socket.emit('displayhive:admin:cts:create_design', { name: delName, html: '', css: '' })
        }),
      { delName },
    )

    await page.reload()
    await expect(page.locator('.p-datatable').first()).toBeVisible({ timeout: 10_000 })

    const delRow = page.locator('tr', { hasText: delName })
    await expect(delRow).toBeVisible({ timeout: 10_000 })
    await delRow.locator('button[title="Delete"]').click()

    await expect(page.getByText(/delete.*design|are you sure/i)).toBeVisible({ timeout: 5_000 })
    await page.getByRole('button', { name: /yes|confirm|delete|ok/i }).first().click()

    await expect(page.locator('tr', { hasText: delName })).toHaveCount(0, { timeout: 10_000 })
  })

  // ---------------------------------------------------------------------------
  // Cleanup
  // ---------------------------------------------------------------------------

  test('cleanup: delete seeded design', async ({ page, backendUrl }) => {
    await gotoDesigns(page, backendUrl)
    if (designId > 0) await deleteDesignById(page, designId)
  })
})
