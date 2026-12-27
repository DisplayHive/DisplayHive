// @vitest-environment jsdom
import { describe, expect, it } from "vitest";

describe("the debug panel's list of missing media", () => {
  it("shows each file with its content and container, on top, and disappears when nothing is missing", async () => {
    document.body.innerHTML = '<div id="debug-panel"><div id="debug-containers"><div id="other"></div></div></div>';
    (globalThis as { __GIT_COMMIT__?: string }).__GIT_COMMIT__ = "test";
    const { initDebugPanel } = await import("./debug-panel");
    initDebugPanel();
    const pushMissingMedia = window.debugPanel!.pushMissingMedia!;

    pushMissingMedia([
      { url: "/static/media/menu%20photo.jpg?v=3", content: "Summer <b>menu</b>", container: "Main" },
      { url: "/static/media/bg.png", content: "Design", container: "" },
    ]);
    const section = document.getElementById("debug-missing-media")!;
    expect(section.parentElement!.firstElementChild).toBe(section); // on top
    expect(section.querySelector("h4")!.textContent).toBe("Missing media (2)");
    const rows = Array.from(section.querySelectorAll(".debug-item"));
    expect(rows[0].querySelector(".debug-label")!.textContent).toBe("Summer <b>menu</b> › Main"); // text, not markup
    expect(rows[0].querySelector(".debug-missing-file")!.textContent).toBe("menu photo.jpg");
    expect((rows[0].querySelector(".debug-missing-file") as HTMLElement).title).toBe("/static/media/menu%20photo.jpg?v=3");
    expect(rows[1].querySelector(".debug-label")!.textContent).toBe("Design");
    expect(section.querySelector("b")).toBeNull();

    pushMissingMedia([]);
    expect(document.getElementById("debug-missing-media")).toBeNull();
  });
});

describe("the debug panel shows titles and values as text", () => {
  it("does not turn markup in a content title, container name or value into elements (it would run on the screen)", async () => {
    document.body.innerHTML = '<div id="debug-panel"><div id="debug-containers"></div></div>';
    (globalThis as { __GIT_COMMIT__?: string }).__GIT_COMMIT__ = "test";
    const { initDebugPanel } = await import("./debug-panel");
    initDebugPanel();
    const evil = '<img src=x onerror="window.__pwned = 1">';
    const panel = window.debugPanel!;
    panel.pushPlaylist!(evil, [{ id: 1, title: evil, duration: 5 }], 1);
    panel.pushLayout!(evil, [{ id: evil, name: evil, top: 0, left: 0, width: 1, height: 1, hasContent: true }]);
    panel.push!(evil, evil, evil, evil);
    const root = document.getElementById("debug-containers")!;
    expect(root.querySelector("img")).toBeNull();
    expect(root.textContent).toContain(evil);
    expect((window as { __pwned?: number }).__pwned).toBeUndefined();
  });
});

describe("the debug panel's values that change every second", () => {
  const setUp = async () => {
    document.body.innerHTML = '<div id="debug-panel"><div id="debug-containers"></div></div>';
    (globalThis as { __GIT_COMMIT__?: string }).__GIT_COMMIT__ = "test";
    const { initDebugPanel } = await import("./debug-panel");
    initDebugPanel();
    return window.debugPanel!.push!;
  };
  const all = () => [...document.querySelectorAll("#debug-section-Timers *")];
  const values = () => [...document.querySelectorAll("#debug-section-Timers .debug-value")].map((el) => el.textContent);

  it("are written without replacing the elements around them (that flickered)", async () => {
    const push = await setUp();
    push("Timers", "Uptime", "Since page load", "1s");
    push("Timers", "Uptime", "Since last upd_content", "—");
    const before = all();

    push("Timers", "Uptime", "Since last upd_content", "<b>2s</b>");

    expect(values()).toEqual(["1s", "<b>2s</b>"]); // as text
    all().forEach((el, i) => expect(el).toBe(before[i]));
    expect(all()).toHaveLength(before.length);
  });

  it("are laid out again when a key is added", async () => {
    const push = await setUp();
    push("Timers", "Uptime", "Since page load", "1s");
    push("Timers", "Clock", "playertime", "12:00");
    push("Timers", "Uptime", "Extra", "x");
    expect(values()).toEqual(["1s", "x", "12:00"]);
  });
});
