/**
 * Plays the `<video class="dh-stream">` elements the handler renders: attaches HLS (hls.js) and DASH (dash.js),
 * switches the sound on where wanted, starts a failed stream again, and lets go of videos that left the screen.
 * The two libraries are loaded only when a stream of their kind is shown.
 */

export type Log = (severity: "debug" | "info" | "warn" | "error", where: string, message: string) => void;

export const RETRY_MS = 5000;
export const SWEEP_MS = 2000;

interface Player {
  /** Stops what belongs to the current attempt. */
  stop: () => void;
  retry?: ReturnType<typeof setTimeout>;
  /** HLS through the browser itself: hls.js could not load the playlist. */
  native?: boolean;
}

const players = new Map<HTMLVideoElement, Player>();

/** Start the video, with sound if it asks for it and the browser lets it. */
function play(video: HTMLVideoElement): void {
  video.muted = video.dataset.streamSound !== "1";
  void video.play()?.catch(() => {
    if (video.muted) return;
    video.muted = true; // the browser does not let sound start on its own
    void video.play()?.catch(() => {});
  });
}

async function attach(video: HTMLVideoElement, player: Player, log: Log): Promise<void> {
  const url = video.dataset.streamSrc ?? "";
  const kind = video.dataset.streamType;
  let dead = false;
  const fail = (reason: string): void => {
    if (dead) return;
    dead = true;
    log("warn", "stream", `${url}: ${reason}, trying again in ${RETRY_MS / 1000} s`);
    player.retry = setTimeout(() => {
      player.stop();
      if (video.isConnected) void attach(video, player, log);
    }, RETRY_MS);
  };
  // A library that is still loading must not attach to a video that is gone meanwhile.
  player.stop = () => {
    dead = true;
  };
  const gone = (): boolean => players.get(video) !== player || !video.isConnected;

  try {
    if (kind === "hls") {
      const { default: Hls } = await import("hls.js");
      if (gone()) return;
      if (Hls.isSupported() && !player.native) {
        const hls = new Hls();
        hls.on(Hls.Events.ERROR, (_event, data) => {
          if (!data.fatal) return;
          // hls.js fetches the playlist itself, so the stream's server has to allow that (CORS). A browser that
          // plays HLS on its own does not need it.
          if (data.details === "manifestLoadError" && video.canPlayType("application/vnd.apple.mpegurl")) {
            log("info", "stream", `${url}: hls.js cannot load it (CORS?), using the browser's own HLS player`);
            player.stop();
            player.native = true;
            void attach(video, player, log);
            return;
          }
          fail(data.details);
        });
        hls.on(Hls.Events.MANIFEST_PARSED, () => play(video));
        hls.loadSource(url);
        hls.attachMedia(video);
        player.stop = () => {
          dead = true;
          hls.destroy();
        };
        return;
      }
      video.src = url; // the browser's own HLS player (no CORS needed, or no Media Source Extensions)
    } else if (kind === "dash") {
      const { MediaPlayer } = await import("dashjs");
      if (gone()) return;
      const dash = MediaPlayer().create();
      dash.on("error", () => fail("DASH error"));
      dash.initialize(video, url, false);
      player.stop = () => {
        dead = true;
        dash.destroy();
      };
      play(video);
      return;
    } else if (video.error || video.getAttribute("src") !== url) {
      video.src = url;
    }
    const onError = (): void => fail("the video cannot be played");
    video.addEventListener("error", onError);
    player.stop = () => {
      dead = true;
      video.removeEventListener("error", onError);
    };
    play(video);
  } catch (error) {
    fail(String(error));
  }
}

/** Forget the videos that are no longer on the page: stop their downloads and their sound. */
export function sweep(): void {
  for (const [video, player] of players) {
    if (video.isConnected) continue;
    players.delete(video);
    clearTimeout(player.retry);
    player.stop();
    video.pause();
    video.removeAttribute("src");
    video.load();
  }
}

/** Start every stream in *element* that does not play yet. */
export function startStreams(element: ParentNode, log: Log): void {
  sweep();
  for (const video of element.querySelectorAll<HTMLVideoElement>("video.dh-stream")) {
    if (players.has(video)) continue;
    const player: Player = { stop: () => {} };
    players.set(video, player);
    void attach(video, player, log);
  }
}
