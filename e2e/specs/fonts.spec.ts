/**
 * E2E tests for user-uploaded custom fonts (Designs page → More actions → Custom Fonts).
 *
 * Covered:
 *  1.  Custom Fonts dialog opens; a disguised non-font file is rejected;
 *      a real TTF uploads and appears in the list; the file is served from
 *      /fonts/<filename> with CORS + font MIME type; the screen page's CSS
 *      includes the @font-face rule; a duplicate name is rejected.
 *  2.  The uploaded font is offered in the Global Styles Font Family
 *      dropdown, and saving the Design persists the CSS font-family value.
 *  3.  Export bundles the font row + fonts/ file; deleting the font removes
 *      the row and file; importing the export in merge mode restores both.
 *  4.  Cleanup removes any fonts/designs created by this suite.
 *
 * Strategy:
 *  - Real TTF bytes come from the bundled screen asset BBHBogle.ttf.
 *  - REST calls (export/import) use the same bearer-login pattern as
 *    importexport.spec.ts; the downloaded ZIP's db.json is inflated with a
 *    small local helper (no zip library dependency).
 *  - All tests run serially on the same worker / isolated DB.
 */

import * as fs from 'node:fs'
import * as path from 'node:path'
import * as zlib from 'node:zlib'
import test, { expect } from './fixtures.js'
import { adminUrl } from './urls.js'
import { TEST_ADMIN_USERNAME, TEST_ADMIN_PASSWORD } from './testAdminCredentials.js'
import type { APIRequestContext, Page } from '@playwright/test'

test.describe.configure({ mode: 'serial' })
test.setTimeout(90_000)

const TTF_PATH = path.resolve(
  import.meta.dirname, '..', '..', 'frontends', 'screen', 'assets', 'BBHBogle.ttf',
)
const TTF_BYTES = fs.readFileSync(TTF_PATH)
const FONT_NAME = 'E2E Custom Font'
const DESIGN_NAME_PREFIX = 'e2e-font-design-'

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

/** Fetch the server's custom font list via socket. */
async function getFonts(page: Page): Promise<any[]> {
  return page.evaluate(
    () =>
      new Promise<any[]>((resolve) => {
        const socket = (window as any).__displayhive_socket__
        if (!socket) { resolve([]); return }
        const t = setTimeout(() => resolve([]), 8_000)
        socket.once('displayhive:admin:stc:upd_fonts', (data: any) => {
          clearTimeout(t)
          resolve(data?.data || [])
        })
        socket.emit('displayhive:admin:cts:get_fonts')
      }),
  )
}

/** Delete a font by id via socket ack. */
async function deleteFontById(page: Page, id: number): Promise<any> {
  return page.evaluate(
    ({ id }: { id: number }) =>
      new Promise<any>((resolve) => {
        const socket = (window as any).__displayhive_socket__
        if (!socket) { resolve({ success: false }); return }
        const t = setTimeout(() => resolve({ success: false, error: 'timeout' }), 8_000)
        socket.emit('displayhive:admin:cts:delete_font', { id }, (ack: any) => {
          clearTimeout(t)
          resolve(ack || { success: false })
        })
      }),
    { id },
  )
}

/** Fetch all designs via socket (for locating the created design's id). */
async function getDesigns(page: Page): Promise<any[]> {
  return page.evaluate(
    () =>
      new Promise<any[]>((resolve) => {
        const socket = (window as any).__displayhive_socket__
        if (!socket) { resolve([]); return }
        const t = setTimeout(() => resolve([]), 8_000)
        socket.once('displayhive:admin:stc:upd_designs', (data: any) => {
          clearTimeout(t)
          resolve(data?.data || [])
        })
        socket.emit('displayhive:admin:cts:get_designs')
      }),
  )
}

/** Delete a design by id via socket (wait for the broadcast). */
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

/** Fetch a design's stored global style map via socket. */
async function getDesignGlobalStyles(page: Page, designId: number): Promise<Record<string, string>> {
  return page.evaluate(
    ({ designId }: { designId: number }) =>
      new Promise<Record<string, string>>((resolve) => {
        const socket = (window as any).__displayhive_socket__
        if (!socket) { resolve({}); return }
        const t = setTimeout(() => resolve({}), 8_000)
        socket.once('displayhive:admin:stc:design_global_styles', (m: any) => {
          clearTimeout(t)
          resolve(m?.design_id === designId || !m?.design_id ? (m?.data || {}) : {})
        })
        socket.emit('displayhive:admin:cts:get_design_global_styles', { design_id: designId })
      }),
    { designId },
  )
}

async function getAuthToken(apiRequest: APIRequestContext, backendUrl: string): Promise<string> {
  const res = await apiRequest.post(`${backendUrl}/admin/api/auth/login`, {
    data: { username: TEST_ADMIN_USERNAME, password: TEST_ADMIN_PASSWORD },
    ignoreHTTPSErrors: true,
  })
  if (!res.ok()) throw new Error(`login failed (${res.status()}): ${await res.text()}`)
  const { token } = await res.json()
  return token
}

/** Inflate a single entry from an in-memory ZIP buffer (same minimal reader
 * as importexport.spec.ts — enough for the entries Python's zipfile writes). */
function readZipEntry(buf: Buffer, entryName: string): Buffer {
  const localHeaderSig = 0x04034b50
  let offset = 0
  while (offset < buf.length - 4) {
    if (buf.readUInt32LE(offset) !== localHeaderSig) {
      offset++
      continue
    }
    const compressionMethod = buf.readUInt16LE(offset + 8)
    const compressedSize = buf.readUInt32LE(offset + 18)
    const nameLen = buf.readUInt16LE(offset + 26)
    const extraLen = buf.readUInt16LE(offset + 28)
    const nameStart = offset + 30
    const name = buf.toString('utf-8', nameStart, nameStart + nameLen)
    const dataStart = nameStart + nameLen + extraLen
    if (name === entryName) {
      const compressed = buf.subarray(dataStart, dataStart + compressedSize)
      return compressionMethod === 0 ? Buffer.from(compressed) : zlib.inflateRawSync(compressed)
    }
    offset = dataStart + compressedSize
  }
  throw new Error(`Zip entry not found: ${entryName}`)
}

async function openFontsDialog(page: Page) {
  await expect(page.locator('[data-tour="page-more-actions"]')).toBeVisible({ timeout: 10_000 })
  await page.locator('[data-tour="page-more-actions"]').click()
  const menuItem = page.locator('[data-tour="designs-fonts"]')
  await expect(menuItem).toBeVisible({ timeout: 5_000 })
  await menuItem.click()
  const dialog = page.locator('.p-dialog', { hasText: 'Custom Fonts' })
  await expect(dialog).toBeVisible({ timeout: 5_000 })
  return dialog
}

// ---------------------------------------------------------------------------
// Suite state
// ---------------------------------------------------------------------------

test.describe('Custom fonts', () => {
  let uploadedFont: any = null
  let tempDesignId = 0

  // -------------------------------------------------------------------------
  // 1. Upload / validation / serving / screen CSS
  // -------------------------------------------------------------------------

  test('dialog rejects a disguised file, uploads a TTF, serves it, and adds @font-face CSS', async ({
    page,
    apiRequest,
    backendUrl,
  }) => {
    await gotoDesigns(page, backendUrl)
    const dialog = await openFontsDialog(page)

    // Disguised file: valid .ttf extension but HTML content must be rejected.
    const fileInput = dialog.locator('#font-upload-file')
    await fileInput.setInputFiles({
      name: 'not-a-font.ttf',
      mimeType: 'font/ttf',
      buffer: Buffer.from('<html><script>alert(1)</script></html>'),
    })
    await dialog.locator('#font-upload-name').fill('E2E Invalid Font')
    await dialog.locator('.font-upload-row').getByRole('button', { name: 'Upload' }).click()
    await expect(dialog.locator('.font-upload-error')).toContainText(/not a valid font/i, { timeout: 5_000 })
    expect((await getFonts(page)).some((f: any) => f.name === 'E2E Invalid Font')).toBe(false)

    // Real TTF upload.
    await fileInput.setInputFiles({
      name: 'BBHBogle.ttf',
      mimeType: 'font/ttf',
      buffer: TTF_BYTES,
    })
    await dialog.locator('#font-upload-name').fill(FONT_NAME)
    await dialog.locator('.font-upload-row').getByRole('button', { name: 'Upload' }).click()

    const row = dialog.locator('.font-row', { hasText: FONT_NAME })
    await expect(row).toBeVisible({ timeout: 10_000 })
    await expect(row).toContainText(/TTF/i)

    const fonts = await getFonts(page)
    uploadedFont = fonts.find((f: any) => f.name === FONT_NAME)
    expect(uploadedFont).toBeTruthy()
    expect(uploadedFont.format).toBe('truetype')
    expect(uploadedFont.css_value).toBe(`'${FONT_NAME}', sans-serif`)
    expect(uploadedFont.url).toMatch(/^\/fonts\/.+\.ttf$/)

    // Served with the right headers and exact bytes.
    const served = await apiRequest.get(`${backendUrl}${uploadedFont.url}`, { ignoreHTTPSErrors: true })
    expect(served.status()).toBe(200)
    expect(served.headers()['content-type']).toContain('font/ttf')
    expect(served.headers()['access-control-allow-origin']).toBe('*')
    expect((await served.body()).equals(TTF_BYTES)).toBe(true)

    const missing = await apiRequest.get(`${backendUrl}/fonts/does-not-exist-1234.ttf`, { ignoreHTTPSErrors: true })
    expect(missing.status()).toBe(404)

    // Screen page (initial HTML) includes the generated @font-face rule.
    const screenPage = await apiRequest.get(`${backendUrl}/`, { ignoreHTTPSErrors: true })
    expect(screenPage.status()).toBe(200)
    const screenHtml = await screenPage.text()
    expect(screenHtml).toContain('@font-face')
    expect(screenHtml).toContain(FONT_NAME)
    // Jinja's tojson escapes the quotes around url('...') as \u0027, but the filename is literal.
    expect(screenHtml).toContain(`/fonts/${uploadedFont.filename}`)

    // Duplicate family names are rejected case-insensitively.
    await fileInput.setInputFiles({
      name: 'another-copy.ttf',
      mimeType: 'font/ttf',
      buffer: TTF_BYTES,
    })
    await dialog.locator('#font-upload-name').fill(FONT_NAME.toLowerCase())
    await dialog.locator('.font-upload-row').getByRole('button', { name: 'Upload' }).click()
    await expect(dialog.locator('.font-upload-error')).toContainText(/already exists/i, { timeout: 5_000 })

    await dialog.locator('.p-dialog-footer').getByRole('button', { name: 'Close' }).click()
    await expect(dialog).toBeHidden({ timeout: 5_000 })
  })

  // -------------------------------------------------------------------------
  // 2. Selectable in Global Styles and persisted as CSS font-family
  // -------------------------------------------------------------------------

  test('font is selectable in Global Styles Font Family and persists the CSS value', async ({
    page,
    backendUrl,
  }) => {
    await gotoDesigns(page, backendUrl)

    const designName = `${DESIGN_NAME_PREFIX}${Math.random().toString(36).slice(2, 8)}`
    await page.getByRole('button', { name: 'New Design' }).click()
    const newDialog = page.locator('.p-dialog', { hasText: 'New Design' })
    await expect(newDialog).toBeVisible({ timeout: 5_000 })
    await newDialog.locator('#design-name').fill(designName)
    await newDialog.getByRole('button', { name: 'Save' }).click()
    await expect(newDialog).toBeHidden({ timeout: 5_000 })

    const row = page.locator('tr', { hasText: designName })
    await expect(row).toBeVisible({ timeout: 10_000 })

    const designs = await getDesigns(page)
    tempDesignId = Number(designs.find((d: any) => d.name === designName)?.id || 0)
    expect(tempDesignId).toBeGreaterThan(0)

    await row.locator('button[title="Edit"]').click()
    const editDialog = page.locator('.p-dialog', { hasText: 'Edit Design' })
    await expect(editDialog).toBeVisible({ timeout: 5_000 })
    // Let design_detail + the initial get_design_global_styles reply settle
    // before interacting (handleGlobalStyles replaces local state).
    await editDialog.getByTestId('design-editor').waitFor({ timeout: 5_000 })
    await page.waitForTimeout(500)

    // Global Styles lives in the Look section (shows when the Design is saved).
    await editDialog.getByTestId('design-section-look').click()
    const fontFamilyField = editDialog
      .locator('.font-properties-grid .field')
      .filter({ has: page.locator('label', { hasText: /^Font Family$/ }) })
    await expect(fontFamilyField).toBeVisible({ timeout: 5_000 })
    // The Font Family Select is editable: its dropdown arrow opens the option list.
    await fontFamilyField.locator('.p-select-dropdown').click()

    const option = page.locator('.p-select-option', { hasText: `${FONT_NAME} (custom)` })
    await expect(option).toBeVisible({ timeout: 5_000 })
    await option.click()

    // Global Styles are saved with the Design like every other field.
    await editDialog.getByRole('button', { name: 'Save' }).click()
    await expect(editDialog).toBeHidden({ timeout: 5_000 })

    await expect.poll(async () => (await getDesignGlobalStyles(page, tempDesignId))['font-family'], { timeout: 10_000 })
      .toBe(`'${FONT_NAME}', sans-serif`)
  })

  // -------------------------------------------------------------------------
  // 3. Export bundles font + file; delete removes both; import restores them
  // -------------------------------------------------------------------------

  test('export/import preserves the font row and file, and delete removes the file', async ({
    page,
    apiRequest,
    backendUrl,
  }) => {
    await gotoDesigns(page, backendUrl)

    const token = await getAuthToken(apiRequest, backendUrl)
    const treeRes = await apiRequest.get(`${backendUrl}/admin/export/tree`, {
      headers: { Authorization: `Bearer ${token}` },
      ignoreHTTPSErrors: true,
    })
    expect(treeRes.ok()).toBe(true)
    const tree = await treeRes.json()
    const fontEntry = (tree.fonts || []).find((f: any) => f.label === FONT_NAME)
    expect(fontEntry).toBeTruthy()
    const fontUuid = fontEntry.uuid

    const exportRes = await apiRequest.post(`${backendUrl}/admin/export/download`, {
      headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
      data: { selection: { fonts: [fontUuid] } },
      ignoreHTTPSErrors: true,
    })
    expect(exportRes.ok()).toBe(true)
    const zipBuf = await exportRes.body()
    const exportedDb = JSON.parse(readZipEntry(zipBuf, 'db.json').toString('utf-8'))
    expect((exportedDb.fonts || []).length).toBe(1)
    expect(exportedDb.fonts[0].name).toBe(FONT_NAME)
    const exportedFontFile = readZipEntry(zipBuf, `fonts/${uploadedFont.filename}`)
    expect(exportedFontFile.equals(TTF_BYTES)).toBe(true)

    // Delete via the dialog UI.
    const dialog = await openFontsDialog(page)
    const row = dialog.locator('.font-row', { hasText: FONT_NAME })
    await expect(row).toBeVisible({ timeout: 5_000 })
    await row.locator('button[title="Delete font"]').click()
    const confirm = page.locator('.p-confirmdialog')
    await expect(confirm).toContainText(new RegExp(`delete custom font "${FONT_NAME}"`, 'i'), { timeout: 5_000 })
    await confirm.getByRole('button', { name: /yes|confirm|delete|ok/i }).first().click()
    await expect(row).toHaveCount(0, { timeout: 10_000 })
    await dialog.locator('.p-dialog-footer').getByRole('button', { name: 'Close' }).click()
    await expect(dialog).toBeHidden({ timeout: 5_000 })

    const afterDelete = await apiRequest.get(`${backendUrl}${uploadedFont.url}`, { ignoreHTTPSErrors: true })
    expect(afterDelete.status()).toBe(404)

    // Import the exported ZIP in merge mode, selecting the font row.
    const previewRes = await apiRequest.post(`${backendUrl}/admin/import/preview`, {
      headers: { Authorization: `Bearer ${token}` },
      multipart: {
        file: {
          name: 'fonts-export.zip',
          mimeType: 'application/zip',
          buffer: zipBuf,
        },
      },
      ignoreHTTPSErrors: true,
    })
    const preview = await previewRes.json()
    expect(previewRes.ok()).toBe(true)
    expect((preview.manifest?.fonts || []).some((f: any) => f.uuid === fontUuid)).toBe(true)

    const confirmRes = await apiRequest.post(`${backendUrl}/admin/import/confirm`, {
      headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
      data: {
        token: preview.token,
        selection: { fonts: [fontUuid] },
        mode: 'merge',
        conflict_resolution: 'skip',
      },
      ignoreHTTPSErrors: true,
    })
    const confirmImport = await confirmRes.json()
    expect(confirmImport.success).toBe(true)
    expect(confirmImport.counts?.fonts).toBe(1)

    await page.reload()
    await expect(page.locator('.p-datatable').first()).toBeVisible({ timeout: 10_000 })
    const fontsAfterImport = await getFonts(page)
    const restored = fontsAfterImport.find((f: any) => f.name === FONT_NAME)
    expect(restored).toBeTruthy()

    const servedAgain = await apiRequest.get(`${backendUrl}/fonts/${restored.filename}`, { ignoreHTTPSErrors: true })
    expect(servedAgain.status()).toBe(200)
    expect((await servedAgain.body()).equals(TTF_BYTES)).toBe(true)
  })

  // -------------------------------------------------------------------------
  // 4. Cleanup
  // -------------------------------------------------------------------------

  test('cleanup: remove test font and disposable design', async ({ page, backendUrl }) => {
    await gotoDesigns(page, backendUrl)

    const fonts = await getFonts(page)
    for (const font of fonts.filter((f: any) => f.name === FONT_NAME)) {
      await deleteFontById(page, Number(font.id))
    }
    if (tempDesignId > 0) {
      await deleteDesignById(page, tempDesignId)
    }

    const remainingFonts = await getFonts(page)
    expect(remainingFonts.some((f: any) => f.name === FONT_NAME)).toBe(false)
  })
})
