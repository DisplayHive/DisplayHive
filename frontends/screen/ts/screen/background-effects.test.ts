// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("beautiful-backgrounds", () => ({}));

let observed: Array<() => void>;
let size: { width: number; height: number };

beforeEach(() => {
  vi.useFakeTimers();
  vi.resetModules();
  observed = [];
  size = { width: 1920, height: 1080 };
  vi.stubGlobal(
    "ResizeObserver",
    class {
      constructor(callback: () => void) {
        observed.push(callback);
      }
      observe() {}
      disconnect() {}
    },
  );
  document.body.innerHTML = '<div id="design-effect-background"></div>';
  const box = document.getElementById("design-effect-background") as HTMLElement;
  Object.defineProperty(box, "clientWidth", { get: () => size.width, configurable: true });
  Object.defineProperty(box, "clientHeight", { get: () => size.height, configurable: true });
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const effect = { name: "star-trail", settings: { "particle-amount": 50 } };
const current = () => document.getElementById("design-effect-background")!.firstElementChild as HTMLElement;
const resized = async (width: number, height: number) => {
  size = { width, height };
  observed.forEach((callback) => callback());
  await vi.advanceTimersByTimeAsync(250);
};

describe("a background effect follows its area", () => {
  it("is built again with the same settings when the area changes size (maximised, restored)", async () => {
    const { applyBackgroundEffect } = await import("./background-effects");
    await applyBackgroundEffect(effect);
    const first = current();
    expect(first.getAttribute("particle-amount")).toBe("50");

    await resized(1280, 720);
    const second = current();
    expect(second).not.toBe(first);
    expect(second.tagName).toBe(first.tagName);
    expect(second.getAttribute("particle-amount")).toBe("50");

    await resized(1920, 1080);
    expect(current()).not.toBe(second);
  });

  it("waits until the size has settled, and ignores changes of a pixel and an area that is hidden", async () => {
    const { applyBackgroundEffect } = await import("./background-effects");
    await applyBackgroundEffect(effect);
    const first = current();

    size = { width: 1921, height: 1080 };
    observed.forEach((callback) => callback());
    await vi.advanceTimersByTimeAsync(250);
    expect(current()).toBe(first); // one pixel: not worth building again

    size = { width: 0, height: 0 };
    observed.forEach((callback) => callback());
    await vi.advanceTimersByTimeAsync(250);
    expect(current()).toBe(first); // hidden: built when it is shown again

    for (const width of [1500, 1400, 1300]) {
      size = { width, height: 800 };
      observed.forEach((callback) => callback()); // a window being dragged reports many sizes
    }
    await vi.advanceTimersByTimeAsync(100);
    expect(current()).toBe(first); // still moving
    await vi.advanceTimersByTimeAsync(150);
    expect(current()).not.toBe(first);
  });

  it("uses the latest settings when it is built again", async () => {
    const { applyBackgroundEffect } = await import("./background-effects");
    await applyBackgroundEffect(effect);
    await applyBackgroundEffect({ name: "star-trail", settings: { "particle-amount": 99 } }); // same effect: attributes only
    expect(current().getAttribute("particle-amount")).toBe("99");
    await resized(1000, 600);
    expect(current().getAttribute("particle-amount")).toBe("99");
  });
});
