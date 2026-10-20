// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from "vitest";

const load = async () => {
  vi.resetModules();
  document.body.innerHTML = `
    <div id="design-background"><img id="bg" src="/static/media/bg.png"></div>
    <div id="scene-containers">
      <div data-container-id="7" data-content-title="Summer menu" data-container-name="Main">
        <img id="pic" src="/static/media/menu%20photo.jpg">
        <video id="clip"><source id="clip-src" src="/static/media/clip.mp4"></video>
      </div>
    </div>
    <img id="own" src="/logo.png">`;
  return import("./missing-media");
};

const fail = (id: string) => document.getElementById(id)!.dispatchEvent(new Event("error"));

describe("missing media", () => {
  beforeEach(() => vi.restoreAllMocks());

  it("names the file and the content (and container) that asked for it", async () => {
    const m = await load();
    m.watchMissingMedia();
    fail("pic");
    expect(m.missingMediaList()).toEqual([
      { url: expect.stringContaining("/static/media/menu%20photo.jpg"), content: "Summer menu", container: "Main" },
    ]);
  });

  it("covers videos and their sources, and the Design's own markup", async () => {
    const m = await load();
    m.watchMissingMedia();
    fail("clip-src");
    fail("bg");
    expect(m.missingMediaList().map((i) => [i.content, i.container])).toEqual([["Summer menu", "Main"], ["Design", ""]]);
  });

  it("ignores the page's own images, renditions (the original is used instead) and repeats", async () => {
    const m = await load();
    m.watchMissingMedia();
    fail("own");
    const pic = document.getElementById("pic") as HTMLImageElement;
    pic.src = "/static/media_renditions/fhd/menu.jpg";
    fail("pic");
    expect(m.missingMediaList()).toEqual([]);
    pic.src = "/static/media/menu.jpg";
    fail("pic");
    fail("pic");
    expect(m.missingMediaList()).toHaveLength(1);
  });

  it("takes a file off the list when it loads after all, and tells the panel about every change", async () => {
    const m = await load();
    const seen: number[] = [];
    m.onMissingMediaChange((items) => seen.push(items.length));
    m.watchMissingMedia();
    fail("pic");
    document.getElementById("pic")!.dispatchEvent(new Event("load"));
    expect(seen).toEqual([0, 1, 0]);
  });

  it("probes the uploaded images of a stylesheet", async () => {
    const m = await load();
    const probes: Array<{ src: string; onerror?: () => void; onload?: () => void }> = [];
    vi.stubGlobal("Image", class { src = ""; onerror?: () => void; onload?: () => void; constructor() { probes.push(this); } });
    m.checkCssMedia('.a { background: url("/static/media/back.jpg") } .b { color: red } .c { background: url(/other/x.png) }', "Summer menu", "Main");
    expect(probes.map((p) => p.src)).toEqual(["/static/media/back.jpg"]); // only uploaded media, once each
    probes[0].onerror?.();
    expect(m.missingMediaList()).toEqual([{ url: "/static/media/back.jpg", content: "Summer menu", container: "Main" }]);
    probes[0].onload?.();
    expect(m.missingMediaList()).toEqual([]);
    vi.unstubAllGlobals();
  });
});

describe("what the playlist forgets", () => {
  it("drops the entries of content that is no longer in the playlist, keeps the Design's", async () => {
    const m = await load();
    m.watchMissingMedia();
    fail("pic");
    fail("bg");
    m.pruneMissingMedia(new Set(["Something else"]));
    expect(m.missingMediaList().map((i) => i.content)).toEqual(["Design"]);
    m.pruneMissingMedia(new Set(["Something else"]));
    expect(m.missingMediaList()).toHaveLength(1);
  });
});
