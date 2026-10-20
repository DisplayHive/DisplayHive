import type { PreviewContainer } from './designPreview'

/**
 * Made-up content for the Design dialog's live preview. It does not come from the running instance (no Layout, no
 * Content, no Screen of yours): a fixed little slide that shows how a Design looks — a heading, running text, a list,
 * a picture area and a clock. The ids are not real container ids, so per-container styles from the Layout editor do
 * not apply here, only the Design's global styles and its own CSS/HTML. The sizes and weights of the text are
 * defaults with no specificity (`:where()`): a Design's Global Styles or CSS win over them, so the preview shows
 * what the Design sets and only falls back to these where it sets nothing.
 */
const DEFAULTS =
  '<style>' +
  ':where(.dh-container-sample-title){font-size:6vh;font-weight:700;line-height:1.1}' +
  ':where(.dh-container-sample-text){font-size:3.4vh;line-height:1.35}' +
  ':where(.dh-container-sample-footer){font-size:3.6vh}' +
  '</style>'
export const SAMPLE_CONTAINERS: Record<string, PreviewContainer> = {
  'sample-title': {
    top: 6, left: 5, width: 90, height: 16,
    html: `${DEFAULTS}<div>Welcome to the Summer Festival</div>`,
  },
  'sample-text': {
    top: 27, left: 5, width: 52, height: 46,
    html:
      '<div>' +
      '<p style="margin:0 0 1.5vh;">Doors open at 10:00. Food, music and workshops for the whole family.</p>' +
      '<ul style="margin:0;padding-left:3vh;">' +
      '<li>10:30 Opening on the main stage</li><li>13:00 Cooking workshop</li><li>16:00 Live band</li></ul></div>',
  },
  'sample-picture': {
    top: 27, left: 62, width: 33, height: 46,
    html:
      '<svg viewBox="0 0 160 120" preserveAspectRatio="xMidYMid slice" style="width:100%;height:100%;display:block;border-radius:1.2vh;">' +
      '<defs><linearGradient id="sample-sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#6bb7ff"/><stop offset="1" stop-color="#d9efff"/></linearGradient></defs>' +
      '<rect width="160" height="120" fill="url(#sample-sky)"/><circle cx="118" cy="34" r="14" fill="#ffd54a"/>' +
      '<path d="M0 96 L38 52 L66 84 L98 40 L160 100 L160 120 L0 120 Z" fill="#4f8f5b"/></svg>',
  },
  'sample-footer': {
    top: 80, left: 5, width: 90, height: 12,
    html:
      '<div style="display:flex;justify-content:space-between;align-items:center;">' +
      '<span>Main stage · Hall A</span><span data-dh-clock="HH:mm" data-dh-timezone="UTC"></span></div>',
  },
}

/** The ratio the preview starts with. */
export const DEFAULT_PREVIEW_RATIO = '16:9'
