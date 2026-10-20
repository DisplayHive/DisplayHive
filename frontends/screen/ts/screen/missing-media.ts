/**
 * Media that could not be loaded, for the debug panel: which file, and which content (and container) asked for it.
 *
 * Images, videos and audio report a failed load with an `error` event, which does not bubble, so one capturing listener
 * on the document sees them all. A CSS background cannot report anything, so the images a stylesheet names are probed
 * with an Image (see checkCssMedia). Which content an element belongs to is written onto its container by
 * container-manager.ts (`data-content-title`, `data-container-name`); the Design's own markup counts as "Design".
 *
 * A failed *rendition* (the smaller copy of an uploaded image, see media-renditions.ts) is not missing media: the screen
 * falls back to the original, and only if that fails too is it reported. The same file that loads later is removed again.
 * Each new entry is also logged as a warning, so it shows in the admin's Logger page.
 */

import { log } from "./logger.js";

export interface MissingMedia {
  /** The URL that failed. */
  url: string;
  /** The content element's title (or "Design"). */
  content: string;
  /** The container's name ("" for the Design). */
  container: string;
}

const MAX_ENTRIES = 200;
const entries = new Map<string, MissingMedia>();
let onChange: ((items: MissingMedia[]) => void) | null = null;

const keyOf = (m: MissingMedia): string => `${m.url}\n${m.content}\n${m.container}`;

/** The list the debug panel shows. */
export function missingMediaList(): MissingMedia[] {
  return Array.from(entries.values());
}

/** The debug panel asks to be told whenever the list changes (and gets it once now). */
export function onMissingMediaChange(listener: (items: MissingMedia[]) => void): void {
  onChange = listener;
  listener(missingMediaList());
}

const changed = (): void => {
  try {
    onChange?.(missingMediaList());
  } catch (_) {
    /* the panel is only an aid */
  }
};

export function reportMissingMedia(item: MissingMedia): void {
  const key = keyOf(item);
  if (entries.has(key)) return;
  if (entries.size >= MAX_ENTRIES) entries.delete(entries.keys().next().value as string);
  entries.set(key, item);
  log("warn", "missing-media", `Missing media ${item.url} (${item.container ? `content "${item.content}", container "${item.container}"` : item.content})`);
  changed();
}

/** The playlist changed: what was missing for content that is no longer in it is forgotten (the Design stays). */
export function pruneMissingMedia(contents: Set<string>): void {
  let removed = false;
  for (const [key, item] of entries) {
    if (item.content !== "Design" && !contents.has(item.content)) {
      entries.delete(key);
      removed = true;
    }
  }
  if (removed) changed();
}

/** The file loaded after all (a retry, or a new upload): drop it from the list. */
export function clearMissingMedia(url: string): void {
  let removed = false;
  for (const [key, item] of entries) {
    if (item.url === url) {
      entries.delete(key);
      removed = true;
    }
  }
  if (removed) changed();
}

const isRendition = (url: string): boolean => url.includes("/static/media_renditions/");
const isLocal = (url: string): boolean => url.startsWith("data:") || url.startsWith("blob:");

/** Which content and container an element belongs to, from what container-manager.ts wrote onto its container. */
function ownerOf(el: Element): { content: string; container: string } {
  const holder = el.closest<HTMLElement>("[data-content-title]");
  if (holder) return { content: holder.dataset.contentTitle || "", container: holder.dataset.containerName || "" };
  if (el.closest("#design-background")) return { content: "Design", container: "" };
  return { content: "", container: "" };
}

function mediaUrl(el: Element): string {
  if (el instanceof HTMLImageElement || el instanceof HTMLMediaElement) return el.currentSrc || el.src || "";
  if (el instanceof HTMLSourceElement) return el.src || "";
  return "";
}

const isMedia = (el: EventTarget | null): el is Element =>
  el instanceof HTMLImageElement || el instanceof HTMLMediaElement || el instanceof HTMLSourceElement;

/** Start watching the page (once). */
export function watchMissingMedia(doc: Document = document): void {
  doc.addEventListener(
    "error",
    (event) => {
      const el = event.target;
      if (!isMedia(el)) return;
      const url = mediaUrl(el);
      if (!url || isLocal(url) || isRendition(url)) return;
      const owner = ownerOf(el);
      if (!owner.content) return; // not part of the content or the Design (the page's own images)
      reportMissingMedia({ url, ...owner });
    },
    true,
  );
  const loaded = (event: Event) => {
    const el = event.target;
    if (isMedia(el)) {
      const url = mediaUrl(el);
      if (url) clearMissingMedia(url);
    }
  };
  doc.addEventListener("load", loaded, true);
  doc.addEventListener("loadeddata", loaded, true);
}

const MEDIA_IN_CSS = /url\(\s*(['"]?)((?:https?:\/\/[^/'")]+)?\/static\/media\/[^'")]+)\1\s*\)/g;

/** Probe the uploaded images a stylesheet names (a background cannot report a failed load itself). */
export function checkCssMedia(css: string, content: string, container: string): void {
  if (typeof Image === "undefined" || !css) return;
  for (const url of new Set(Array.from(css.matchAll(MEDIA_IN_CSS), (m) => m[2]))) {
    const probe = new Image();
    probe.onload = () => clearMissingMedia(url);
    probe.onerror = () => reportMissingMedia({ url, content, container });
    probe.src = url;
  }
}
