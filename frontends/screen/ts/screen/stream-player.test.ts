// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { RETRY_MS, startStreams, sweep } from "@plugins/displayhive.stream/screen/player";

const hls = vi.hoisted(() => ({
  instances: [] as { destroy: ReturnType<typeof vi.fn>; url: string; handlers: Map<string, (e: string, d: unknown) => void> }[],
}));

vi.mock("hls.js", () => ({
  default: class {
    static isSupported = () => true;
    static Events = { ERROR: "error", MANIFEST_PARSED: "parsed" };
    url = "";
    handlers = new Map<string, (e: string, d: unknown) => void>();
    destroy = vi.fn();
    constructor() {
      hls.instances.push(this);
    }
    on(name: string, fn: (e: string, d: unknown) => void) {
      this.handlers.set(name, fn);
    }
    loadSource(url: string) {
      this.url = url;
    }
    attachMedia() {}
  },
}));

const log = vi.fn();
let play: ReturnType<typeof vi.fn>;

const show = (attributes: string): HTMLVideoElement => {
  document.body.innerHTML = `<div><video class="dh-stream" ${attributes}></video></div>`;
  return document.querySelector("video")!;
};

beforeEach(() => {
  hls.instances.length = 0;
  play = vi.fn().mockResolvedValue(undefined);
  HTMLMediaElement.prototype.play = play as unknown as () => Promise<void>;
  HTMLMediaElement.prototype.pause = vi.fn();
  HTMLMediaElement.prototype.load = vi.fn();
});

afterEach(() => {
  document.body.innerHTML = "";
  sweep();
  vi.useRealTimers();
});

describe("stream player", () => {
  it("attaches an HLS stream once, and lets go of it when it leaves the screen", async () => {
    show('data-stream-src="https://x/a.m3u8" data-stream-type="hls"');
    startStreams(document.body, log);
    startStreams(document.body, log);
    await vi.waitFor(() => expect(hls.instances).toHaveLength(1));
    expect(hls.instances[0]!.url).toBe("https://x/a.m3u8");
    document.body.innerHTML = "";
    sweep();
    expect(hls.instances[0]!.destroy).toHaveBeenCalled();
  });

  it("starts a failed stream again", async () => {
    show('data-stream-src="https://x/a.m3u8" data-stream-type="hls"');
    startStreams(document.body, log);
    await vi.waitFor(() => expect(hls.instances).toHaveLength(1));
    vi.useFakeTimers();
    hls.instances[0]!.handlers.get("error")!("error", { fatal: true, details: "manifestLoadError" });
    await vi.advanceTimersByTimeAsync(RETRY_MS);
    vi.useRealTimers();
    await vi.waitFor(() => expect(hls.instances).toHaveLength(2));
    expect(hls.instances[0]!.destroy).toHaveBeenCalled();
  });

  it("hands a playlist hls.js may not load to the browser's own player", async () => {
    HTMLMediaElement.prototype.canPlayType = () => "maybe";
    const video = show('data-stream-src="http://x/a.m3u8" data-stream-type="hls"');
    startStreams(document.body, log);
    await vi.waitFor(() => expect(hls.instances).toHaveLength(1));
    hls.instances[0]!.handlers.get("error")!("error", { fatal: true, details: "manifestLoadError" });
    await vi.waitFor(() => expect(video.getAttribute("src")).toBe("http://x/a.m3u8"));
    expect(hls.instances[0]!.destroy).toHaveBeenCalled();
    expect(hls.instances).toHaveLength(1);
    HTMLMediaElement.prototype.canPlayType = () => "";
  });

  it("is muted unless sound is wanted, and falls back to muted when the browser refuses", async () => {
    const quiet = show('data-stream-src="https://x/a.mp4" data-stream-type="file"');
    startStreams(document.body, log);
    expect(quiet.muted).toBe(true);
    expect(quiet.getAttribute("src")).toBe("https://x/a.mp4");

    play.mockRejectedValueOnce(new Error("NotAllowedError"));
    const loud = show('data-stream-src="https://x/b.mp4" data-stream-type="file" data-stream-sound="1"');
    startStreams(document.body, log);
    expect(loud.muted).toBe(false);
    await vi.waitFor(() => expect(loud.muted).toBe(true));
  });
});
