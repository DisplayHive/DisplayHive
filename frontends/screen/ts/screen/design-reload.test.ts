// @vitest-environment jsdom
import { describe, expect, it, vi } from "vitest";

describe("when a Design change needs the page to reload", () => {
  const load = async () => {
    vi.resetModules();
    return (await import("./socket-handlers")).needsReloadForDesignHtml;
  };

  it("never for the first Design HTML, nor for the same one again", async () => {
    const needs = await load();
    expect(needs('<div class="a"></div>')).toBe(false);
    expect(needs('<div class="a"></div>')).toBe(false);
  });

  it("not for a change of plain HTML: the screen updates in place", async () => {
    const needs = await load();
    needs("<div>one</div>");
    expect(needs("<div>two</div>")).toBe(false);
  });

  it("only when scripts are involved, before or after the change", async () => {
    const needs = await load();
    needs("<div>plain</div>");
    expect(needs("<div>plain</div><script>run()</script>")).toBe(true);
    expect(needs("<div>plain</div>")).toBe(true); // the script goes away: it must stop running
    expect(needs("<div>plain again</div>")).toBe(false);
  });
});
