/**
 * The rules of the screen client's stylesheet that decide how content looks, for the preview documents, which do not
 * load it. Keep in step with frontends/screen/assets/screen.css. Put them before the Design's CSS, so it can override.
 */
export const CONTENT_BASE_CSS =
  ':where(body){font-size:1.48vh}' +
  '.pt-color{background-color:var(--pt-color,transparent);width:1.85vh}' +
  '.pt-color-swatch{display:inline-block;width:1.3vh;height:1.3vh;background:var(--pt-color,transparent);border-radius:2px;margin-right:4px;vertical-align:middle}'
