# Stream

The **Stream** plugin plays a live stream or a video from an address in a container. It is switched on by default;
pick the field handler **Stream (HLS, DASH, Video)** for a field of a content type or as a container's default content.

## Settings of a field

| Setting | Meaning |
|---|---|
| Address | `http://` or `https://` address of the stream or video. |
| Kind of stream | *Automatic* goes by the address: `.m3u8` is HLS, `.mpd` is DASH, anything else a video file. Choose the kind yourself for an address without such an ending. |
| Picture | Show the whole picture, fill the container (crop) or stretch. |
| Sound on | Off by default. |

## What plays

* **HLS** and **DASH**, live and on demand.
* **Video files** (MP4, WebM), played in a loop.
* **RTSP and RTMP do not play in a browser** (most cameras, OBS output). Put a gateway such as
  [MediaMTX](https://github.com/bluenviron/mediamtx) in front, which offers them as HLS.

A stream that fails or is not on air yet is tried again every five seconds.

## What the screen needs

* **The screen fetches the stream itself**, not the DisplayHive server: every screen must be able to reach the address.
* **HLS and DASH need CORS**: the stream's server has to send `Access-Control-Allow-Origin`. (VLC does not care, a
  browser does.) Without it, HLS still plays on a browser with its own HLS player (recent Chromium); DASH does not.
* A screen served over **https** plays only `https://` streams.
* **Codecs**: the screen's browser must decode the stream. Some Chromium and Firefox builds lack H.264 and AAC.
* **Sound**: browsers start a video with sound only if they are allowed to. Start the kiosk's Chromium with
  `--autoplay-policy=no-user-gesture-required`; otherwise the stream plays muted.

The admin's preview shows video files; HLS and DASH start on the screens only.
A stream is not available while a screen is offline.
