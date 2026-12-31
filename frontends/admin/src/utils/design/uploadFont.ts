/**
 * Upload one custom font file to POST /admin/api/fonts/upload (multipart,
 * streamed to disk server-side — see application/admin/fonts/routes.py).
 *
 * XMLHttpRequest rather than fetch(): it's the only browser API that reports
 * upload progress. Same approach as utils/media/uploadMedia.ts.
 */

import type { CustomFont } from '../../types/models'

/** Must match MAX_FONT_SIZE in application/utils/fonts.py. */
export const MAX_FONT_UPLOAD_BYTES = 10 * 1024 * 1024

export type FontUploadResult =
  | { success: true; id: number; font: CustomFont }
  | { success: false; error: string }

export const uploadFont = (
  file: File,
  name: string,
  authHeader: Record<string, string>,
  onProgress?: (loaded: number, total: number) => void,
): Promise<FontUploadResult> => {
  if (file.size > MAX_FONT_UPLOAD_BYTES) {
    // Don't send 10+ MB just to be told so.
    return Promise.resolve({ success: false, error: `Font file is too large (max ${MAX_FONT_UPLOAD_BYTES / 1024 / 1024} MB).` })
  }

  const body = new FormData()
  body.append('file', file, file.name)
  body.append('name', name)

  return new Promise((resolve) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', '/admin/api/fonts/upload')
    for (const [key, value] of Object.entries(authHeader)) xhr.setRequestHeader(key, value)
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress?.(e.loaded, e.total)
    }
    xhr.onload = () => {
      let result: Partial<FontUploadResult> & { error?: string } = {}
      try {
        result = JSON.parse(xhr.responseText)
      } catch {
        // e.g. a reverse proxy's own HTML error page
      }
      if (xhr.status >= 200 && xhr.status < 300 && result.success) {
        resolve(result as FontUploadResult)
      } else if (xhr.status === 413) {
        resolve({ success: false, error: result.error || 'Font file is too large for the server (check the reverse proxy limit)' })
      } else if (xhr.status === 401 || xhr.status === 403) {
        resolve({ success: false, error: result.error || 'Not allowed — session expired or missing the Designs edit right' })
      } else {
        resolve({ success: false, error: result.error || `Upload failed (HTTP ${xhr.status})` })
      }
    }
    xhr.onerror = () => resolve({ success: false, error: 'Network error during upload' })
    xhr.send(body)
  })
}
