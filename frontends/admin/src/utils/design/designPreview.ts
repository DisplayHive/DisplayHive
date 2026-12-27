/**
 * Shared "render this as it would actually look on screen" iframe-srcdoc
 * builder — used by both the Content edit page's live preview
 * (ContentEditView.vue) and the Content list's row-expansion preview
 * (ContentTable.vue, fed by the backend's build_scene_containers). Each
 * container is absolutely positioned per its real Layout geometry (vh/vw)
 * and tagged with the same .dh-container/.dh-container-<id> classes the
 * real screen client adds in container-manager.ts — a Design's global/
 * per-container style CSS layers target exactly those selectors, so without
 * them here that CSS silently matches nothing.
 */
import { CONTENT_BASE_CSS } from './contentBaseCss'
import { getEffectDefinition } from './backgroundEffects'
import { loadIcon } from '../media/iconLibraries'
import type { DefaultColor } from '../../types/models'
// `?raw` inlines the pre-built bundle's source as a string at build time —
// see LayoutCanvasEditor.vue for why this has to be literal <script> content
// rather than a normal import/evaluation inside a sandboxed srcdoc iframe.
import bbScriptSource from 'beautiful-backgrounds?raw'

const bbScriptSourceSafe = bbScriptSource.replace(/<\/script/gi, '<\\/script')

export interface DesignPreviewPayload {
  html: string
  css: string
  background_effect: { name: string; settings: Record<string, unknown> } | null
  /** Active Design's color palette — used by the icon-color picker's
   * swatches, not by rendering (icon colors arrive already resolved in the
   * container HTML). */
  default_colors?: DefaultColor[]
}

/** How a container's text looks in the preview document (computed CSS values). */
export interface ContainerTextStyle {
  fontFamily: string
  fontSize: string
  fontWeight: string
  fontStyle: string
  color: string
  lineHeight: string
  textAlign: string
  letterSpacing: string
  textTransform: string
}

export interface PreviewContainer {
  top: number
  left: number
  width: number
  height: number
  html: string
}

// Attribute-value escaping for the effect's custom-element tag — the
// settings values come from the backend (a Design's stored JSON), not from
// this file's own trusted template literals, so they need escaping same as
// any other data interpolated into an HTML string.
const escapeAttr = (v: string): string =>
  v.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;')

function buildEffectFragment(effect: DesignPreviewPayload['background_effect'] | null | undefined): string {
  if (!effect) return ''
  const def = getEffectDefinition(effect.name)
  if (!def) return ''
  const attrs = def.params
    .map((p) => {
      const value = effect.settings[p.key] ?? p.default
      const attrValue = Array.isArray(value) ? value.join(',') : String(value)
      return `${p.key}="${escapeAttr(attrValue)}"`
    })
    .join(' ')
  return (
    `<div id="design-effect-background" style="position:absolute;inset:0;overflow:hidden;">` +
    `<${def.tag} style="display:block;width:100%;height:100%;" ${attrs}></${def.tag}></div>` +
    `<script type="module">${bbScriptSourceSafe}</script>` +
    EFFECT_RESIZE_SCRIPT
  )
}

// The effect's canvas takes its size when it is created and does not follow the frame (the admin window is
// maximised or restored, the dialog grows): the effect element is made again, with the same attributes, once the frame has
// settled on its new size.
const EFFECT_RESIZE_SCRIPT = `<script>
(function () {
  var timer;
  window.addEventListener('resize', function () {
    clearTimeout(timer);
    timer = setTimeout(function () {
      var box = document.getElementById('design-effect-background');
      var old = box && box.firstElementChild;
      if (old) box.replaceChild(old.cloneNode(false), old);
    }, 200);
  });
})();
</script>`

/** Strip hardcoded width/height off the SVG root so it scales to its wrapper,
 * and force a configured color (already a literal CSS color) onto it —
 * mirrors icon-resolver.ts's styleSvg on the screen client. */
// A plain CSS colour only: a value with quotes or angle brackets would put markup into the SVG (the colour comes from
// content, not from the admin page). Anything else is ignored and the icon keeps its own colours.
const SAFE_COLOR = /^(#[0-9a-f]{3,8}|[a-z]{3,30}|(?:rgb|rgba|hsl|hsla)\([0-9a-z.,%\s/-]{1,60}\))$/i

function styleIconSvg(svg: string, color: string | null): string {
  if (color && !SAFE_COLOR.test(color.trim())) color = null
  return svg.replace(/<svg\b([^>]*)>/i, (_match, rawAttrs: string) => {
    let attrs = rawAttrs.replace(/\s+(width|height)="[^"]*"/gi, '')
    let style = 'height:100%;width:auto;display:block;'
    if (color) {
      style += `color:${color};`
      attrs = attrs.replace(
        /\s+(fill|stroke)="([^"]*)"/gi,
        (m: string, prop: string, val: string) =>
          val.trim().toLowerCase() === 'none' ? m : ` ${prop}="${color}"`,
      )
    }
    return `<svg${attrs} style="${style}">`
  })
}

// 'icon' fields render as a <div data-dh-icon-library data-dh-icon-name>
// placeholder (the backend can't read the icon SVGs — they ship as npm
// packages bundled into the frontends, not backend-readable files — see
// render_content_fields in application/admin/content/helper.py) that's
// normally resolved to real inline SVG client-side after DOM insertion
// (icon-resolver.ts, screen client only, via container-manager.ts). This
// preview is a srcdoc string for a sandboxed iframe with no
// allow-same-origin, so it gets an opaque origin — a <script> running inside
// it can't fetch same-server static files (no CORS headers on them, and the
// opaque origin makes the fetch cross-origin) the way the real screen client
// can. So placeholders are resolved here instead, in the real (non-sandboxed)
// admin page, before the srcdoc string is ever assembled.
export async function resolveIconPlaceholders(html: string): Promise<string> {
  if (!html.includes('data-dh-icon-library')) return html
  const doc = new DOMParser().parseFromString(`<div>${html}</div>`, 'text/html')
  const els = Array.from(doc.querySelectorAll<HTMLElement>('[data-dh-icon-library]'))
  await Promise.all(
    els.map(async (el) => {
      const library = el.getAttribute('data-dh-icon-library')
      const name = el.getAttribute('data-dh-icon-name')
      if (!library || !name) return
      const svg = await loadIcon(library, name)
      if (svg) el.innerHTML = styleIconSvg(svg, el.getAttribute('data-dh-icon-color'))
    }),
  )
  return doc.body.firstElementChild?.innerHTML ?? html
}

// [data-dh-clock] and [data-dh-countdown] placeholders are normally ticked
// by the real screen client (clock.ts/countdown.ts) after DOM insertion —
// this sandboxed srcdoc has no access to that bundle, so it gets its own
// minimal, self-contained tick script (no fetch/DOM-outside-iframe access
// needed, so `sandbox="allow-scripts"` alone is enough to run it). Mirrors
// the token formats of both modules; kept in sync by hand since it can't
// import them into a plain string template.
// Tells the admin how each container's text looks in this document (font, size, colour …), so that
// editing in the preview (components/contentEdit/PreviewEditLayer.vue) can use the same: the admin
// cannot look into this sandboxed document, it can only be told. Sent once the page has loaded.
const STYLE_REPORT_SCRIPT = `<script>
(function () {
  function report() {
    var out = {};
    var boxes = document.querySelectorAll('.dh-container');
    for (var i = 0; i < boxes.length; i++) {
      var m = /dh-container-(\\d+)/.exec(boxes[i].className);
      if (!m) continue;
      var target = boxes[i].querySelector(':scope > :not(style):not(script)') || boxes[i];
      var cs = getComputedStyle(target);
      out[m[1]] = { fontFamily: cs.fontFamily, fontSize: cs.fontSize, fontWeight: cs.fontWeight, fontStyle: cs.fontStyle,
        color: cs.color, lineHeight: cs.lineHeight, textAlign: cs.textAlign, letterSpacing: cs.letterSpacing, textTransform: cs.textTransform };
    }
    parent.postMessage({ type: 'dh-preview-styles', styles: out }, '*');
  }
  window.addEventListener('load', function () { setTimeout(report, 200); });
})();
</script>`

const TICK_SCRIPT = `<script>
(function () {
  function fmtClock(d, fmt, tz) {
    try {
      var p = new Intl.DateTimeFormat('en-US', { timeZone: tz || 'UTC', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false, weekday: 'long' }).formatToParts(d);
      var p12 = new Intl.DateTimeFormat('en-US', { timeZone: tz || 'UTC', hour: 'numeric', hour12: true }).formatToParts(d);
      var wdShort = new Intl.DateTimeFormat('en-US', { timeZone: tz || 'UTC', weekday: 'short' }).format(d);
      var get = function (t) { var m = p.find(function (x) { return x.type === t; }); return m ? m.value : ''; };
      var get12 = function (t) { var m = p12.find(function (x) { return x.type === t; }); return m ? m.value : ''; };
      var year = get('year'), month = get('month'), day = get('day');
      var h24 = parseInt(get('hour'), 10) % 24, minute = get('minute'), second = get('second');
      var wdFull = get('weekday'), h12raw = parseInt(get12('hour'), 10), h12 = h12raw === 0 ? 12 : h12raw;
      var period = (get12('dayPeriod') || (h24 < 12 ? 'AM' : 'PM')).toUpperCase();
      return fmt.replace(/\\\\(.)|\\[([^\\]]*)\\]|YYYY|YY|dddd|ddd|MM|M|DD|D|HH|H|hh|h|mm|m|ss|s|A|a/g, function (t, escaped, literal) {
        if (escaped !== undefined) return escaped;
        if (literal !== undefined) return literal;
        switch (t) {
          case 'YYYY': return year; case 'YY': return year.slice(-2);
          case 'dddd': return wdFull; case 'ddd': return wdShort;
          case 'MM': return month; case 'M': return String(parseInt(month, 10));
          case 'DD': return day; case 'D': return String(parseInt(day, 10));
          case 'HH': return String(h24).padStart(2, '0'); case 'H': return String(h24);
          case 'hh': return String(h12).padStart(2, '0'); case 'h': return String(h12);
          case 'mm': return minute; case 'm': return String(parseInt(minute, 10));
          case 'ss': return second; case 's': return String(parseInt(second, 10));
          case 'A': return period; case 'a': return period.toLowerCase();
          default: return t;
        }
      });
    } catch (e) { return fmt; }
  }
  function fmtCountdown(remainingMs, fmt) {
    var totalSeconds = Math.max(0, Math.floor(remainingMs / 1000));
    var days = Math.floor(totalSeconds / 86400);
    var hours = Math.floor((totalSeconds % 86400) / 3600);
    var minutes = Math.floor((totalSeconds % 3600) / 60);
    var seconds = totalSeconds % 60;
    return fmt.replace(/\\\\(.)|\\[([^\\]]*)\\]|DD|D|HH|H|mm|m|ss|s/g, function (t, escaped, literal) {
      if (escaped !== undefined) return escaped;
      if (literal !== undefined) return literal;
      switch (t) {
        case 'DD': return String(days).padStart(2, '0'); case 'D': return String(days);
        case 'HH': return String(hours).padStart(2, '0'); case 'H': return String(hours);
        case 'mm': return String(minutes).padStart(2, '0'); case 'm': return String(minutes);
        case 'ss': return String(seconds).padStart(2, '0'); case 's': return String(seconds);
        default: return t;
      }
    });
  }
  function tick() {
    var now = new Date();
    document.querySelectorAll('[data-dh-clock]').forEach(function (el) {
      el.textContent = fmtClock(now, el.getAttribute('data-dh-clock') || 'HH:mm:ss', el.getAttribute('data-dh-timezone') || 'UTC');
    });
    document.querySelectorAll('[data-dh-countdown]').forEach(function (el) {
      var target = new Date(el.getAttribute('data-dh-countdown-target') || '').getTime();
      if (isNaN(target)) { el.textContent = ''; return; }
      var finishedText = el.getAttribute('data-dh-countdown-finished') || '';
      var remainingMs = target - now.getTime();
      el.textContent = (remainingMs <= 0 && finishedText) ? finishedText : fmtCountdown(remainingMs, el.getAttribute('data-dh-countdown-format') || 'DD:HH:mm:ss');
    });
  }
  tick();
  setInterval(tick, 1000);
})();
</script>`

export async function buildDesignPreviewSrcdoc(
  design: DesignPreviewPayload | null | undefined,
  containers: Record<string, PreviewContainer> | null | undefined,
): Promise<string> {
  if (!design) return ''
  const containersHtml = (
    await Promise.all(
      Object.entries(containers || {}).map(async ([id, c]) => {
        const html = await resolveIconPlaceholders(c.html)
        return `<div class="dh-container dh-container-${id}" style="position:absolute;top:${c.top}vh;left:${c.left}vw;width:${c.width}vw;height:${c.height}vh;">${html}</div>`
      }),
    )
  ).join('')
  return (
    `<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;padding:0;width:100%;height:100%;overflow:hidden;position:relative;}${CONTENT_BASE_CSS}${design.css}</style></head>` +
    `<body>${buildEffectFragment(design.background_effect)}<div style="position:relative;">${design.html}</div>${containersHtml}${TICK_SCRIPT}${STYLE_REPORT_SCRIPT}</body></html>`
  )
}
