// @vitest-environment jsdom
import { describe, expect, it, vi } from "vitest";

const load = async () => {
  vi.resetModules();
  document.body.innerHTML = '<div id="root"><img id="pic" src="/static/media/a.png"></div>';
  return import("./media-renditions");
};

describe("a missing rendition is reported and used again once the server rendered it", () => {
  it("falls back to the original, asks the server once, and swaps back when told", async () => {
    const m = await load();
    const asked: string[] = [];
    m.setRenditionReporter((url) => asked.push(url));
    const pic = document.getElementById("pic") as HTMLImageElement;

    m.adaptMediaImages(document.getElementById("root")!);
    expect(pic.getAttribute("src")).toBe("/static/media_renditions/fhd/a.png");

    pic.dispatchEvent(new Event("error")); // the rendition is not there
    expect(pic.getAttribute("src")).toBe("/static/media/a.png");
    expect(asked).toEqual(["/static/media/a.png"]);

    // another image of the same file on another scene: still only one request per page load
    document.body.insertAdjacentHTML("beforeend", '<img id="again" src="/static/media/a.png">');
    m.adaptMediaImages(document.body);
    expect(m.preferredUrl("/static/media/a.png")).toBe("/static/media/a.png"); // known to be missing: no second try
    expect(asked).toHaveLength(1);

    m.renditionsReady("/static/media/a.png");           // the server rendered it
    expect(pic.getAttribute("src")).toBe("/static/media_renditions/fhd/a.png");
    expect(m.preferredUrl("/static/media/a.png")).toBe("/static/media_renditions/fhd/a.png");
  });

  it("does nothing without a reporter, and survives one that throws", async () => {
    const m = await load();
    const pic = document.getElementById("pic") as HTMLImageElement;
    m.adaptMediaImages(document.body);
    pic.dispatchEvent(new Event("error"));
    expect(pic.getAttribute("src")).toBe("/static/media/a.png");

    const m2 = await load();
    m2.setRenditionReporter(() => {
      throw new Error("boom");
    });
    const pic2 = document.getElementById("pic") as HTMLImageElement;
    m2.adaptMediaImages(document.body);
    expect(() => pic2.dispatchEvent(new Event("error"))).not.toThrow();
    expect(pic2.getAttribute("src")).toBe("/static/media/a.png");
  });
});
