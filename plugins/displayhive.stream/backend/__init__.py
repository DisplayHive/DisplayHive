"""Stream: a live stream or video from an address, played in the container.

The HTML is a ``<video>`` that names the address and the kind of stream. An MP4 or WebM file plays by itself (also in
the admin's preview); HLS and DASH are attached by the plugin's screen module (screen/). The video is always muted in
the HTML, so that the browser lets it start; the screen module switches the sound on where that is wanted.

Settings: ``<name>`` (the address), ``<name>__type`` (auto, hls, dash, file), ``<name>__sound``, ``<name>__fit``.
"""

import json
import urllib.parse
from html import escape as _html_escape

from markupsafe import Markup

from application.plugins.handlers import FieldHandler, RenderContext

TYPES = ('hls', 'dash', 'file')
FITS = ('contain', 'cover', 'fill')


def _stream_type(chosen, path: str) -> str:
    """The chosen kind; with "auto" the one the address ends in, else a plain video file."""
    if chosen in TYPES:
        return chosen
    path = path.lower()
    if path.endswith('.m3u8'):
        return 'hls'
    if path.endswith('.mpd'):
        return 'dash'
    return 'file'


class Handler(FieldHandler):
    id = 'stream'

    def render(self, rc: RenderContext):
        if not rc.has_value:
            return None
        url = str(rc.value).strip()
        if not url:
            return None
        parsed = urllib.parse.urlparse(url)
        # What a browser can play comes over http(s); rtsp://, rtmp:// … need a gateway that turns them into HLS.
        if parsed.scheme.lower() not in ('http', 'https') or not parsed.netloc:
            return ''
        kind = _stream_type(rc.option('type', 'auto'), parsed.path)
        fit = rc.option('fit', 'contain')
        if fit not in FITS:
            fit = 'contain'
        sound = ' data-stream-sound="1"' if rc.option('sound', False) else ''
        src = _html_escape(url)
        # HLS and DASH get no `src`: the screen module attaches them.
        native = f' src="{src}" loop' if kind == 'file' else ''
        return Markup(
            f'<video class="dh-stream" data-stream-src="{src}" data-stream-type="{kind}"{sound}{native}'
            f' autoplay muted playsinline style="width:100%;height:100%;object-fit:{fit};"></video>'
        )

    def default_values(self, packed: str) -> dict:
        try:
            parsed = json.loads(packed)
            return {'default': parsed.get('url', ''), 'default__type': parsed.get('type', 'auto'),
                    'default__sound': parsed.get('sound', False), 'default__fit': parsed.get('fit', 'contain')}
        except (ValueError, TypeError, AttributeError):
            return {'default': packed, 'default__type': 'auto', 'default__sound': False, 'default__fit': 'contain'}


def register(api):
    api.fieldhandlers.add(Handler())
