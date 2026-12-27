import { describe, expect, it } from 'vitest'
import { buildDesignPreviewSrcdoc } from '../design/designPreview'

// The preview frame cannot import the formatters, it carries its own copy as text: run that copy.
describe('the preview frame’s clock and countdown script', () => {
  it('takes literal text as the screen does', async () => {
    const html = await buildDesignPreviewSrcdoc(
      { css: '', html: '' } as Parameters<typeof buildDesignPreviewSrcdoc>[0],
      { 1: { top: 0, left: 0, width: 1, height: 1, html: '' } },
    )
    const script = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map((m) => m[1]!).find((s) => s.includes('fmtCountdown'))!
    const fns = new Function('setInterval', 'document', `${script.replace('(function () {', '').replace(/\}\)\(\);\s*$/, '')}; return { fmtClock, fmtCountdown }`)(
      () => 0,
      { querySelectorAll: () => [] },
    )
    expect(fns.fmtCountdown(3 * 86400 * 1000, '[Day]: D \\D=D')).toBe('Day: 3 D=3')
    expect(fns.fmtClock(new Date('2024-06-07T14:05:09Z'), '\\[HH:mm\\] [ss]', 'UTC')).toBe('[14:05] ss')
  })
})
