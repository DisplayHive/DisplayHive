"""A screen found a smaller copy (rendition) of an uploaded image missing: render it again.

The renditions (FHD / 4K / 8K) are made when an image is uploaded and backfilled at startup and after an import
(application/admin/media/renditions.py). If one is deleted while the system runs, the screens fall back to the original
and say so with ``displayhive:screen:cts:missing_rendition`` ``{url}`` (the original's address, ``/static/media/<rel>``).
The server renders what is missing for that file in the background, once per file per hour, and then tells the
screen it can use them (``displayhive:screen:stc:rendition_ready``).
"""

import logging
import os
import threading
import time
from urllib.parse import unquote, urlparse

from flask import request

logger = logging.getLogger(__name__)

RETRY_AFTER_SECONDS = 3600          # a file is tried again no sooner than this (a tier the source cannot fill never exists)
_MEDIA_PREFIX = '/static/media/'
_attempted: dict = {}               # media-relative path -> time of the last attempt
_state_lock = threading.Lock()
_render_lock = threading.Lock()     # one rendering at a time: Pillow work is heavy, and the screens may all ask at once


def media_rel_from_url(url, media_root: str):
    """The media-relative path an original's address names, or None if it is not a file inside the media folder."""
    if not isinstance(url, str) or len(url) > 1000:
        return None
    path = unquote(urlparse(url).path)
    if not path.startswith(_MEDIA_PREFIX):
        return None
    rel = os.path.normpath(path[len(_MEDIA_PREFIX):]).replace(os.sep, '/')
    if rel.startswith('..') or rel.startswith('/') or rel in ('', '.'):
        return None
    root = os.path.realpath(media_root)
    full = os.path.realpath(os.path.join(root, rel))
    return rel if full.startswith(root + os.sep) and os.path.isfile(full) else None


def is_device(sid: str) -> bool:
    """Is *sid* the connection of a screen (not an admin or an anonymous socket)?"""
    from application.socketio_handlers.lifecycle import connected_devices
    return any(info.get('sid') == sid for info in list(connected_devices.values()))


def should_try(rel: str, now: float = None) -> bool:
    """Is it time to render *rel*? (Records the attempt.)"""
    now = time.monotonic() if now is None else now
    with _state_lock:
        if len(_attempted) > 5000:
            for old in [r for r, t in _attempted.items() if now - t > RETRY_AFTER_SECONDS]:
                del _attempted[old]
        last = _attempted.get(rel)
        if last is not None and now - last < RETRY_AFTER_SECONDS:
            return False
        _attempted[rel] = now
        return True


def register_rendition_handlers(socketio, app, db):
    """Register the missing-rendition handler for screen devices."""
    from application.admin.media import renditions as media_renditions

    media_root = app.config['MEDIA_FOLDER']
    renditions_root = app.config['MEDIA_RENDITIONS_FOLDER']

    @socketio.on('displayhive:screen:cts:missing_rendition')
    def handle_missing_rendition(data=None):
        """Render the missing renditions of one uploaded image, if it exists. No answer; ``rendition_ready`` follows."""
        sid = request.sid
        if not isinstance(data, dict) or not is_device(sid):
            return
        url = data.get('url')
        rel = media_rel_from_url(url, media_root)
        if rel is None or not should_try(rel):
            return

        def _job():
            with _render_lock:
                created = media_renditions.run_blocking(
                    media_renditions.render_renditions, os.path.join(media_root, rel), renditions_root, rel)
            if created:
                logger.info('Rendered the missing renditions of %s (%s) on request of a screen', rel, ', '.join(created))
                socketio.emit('displayhive:screen:stc:rendition_ready', {'url': url}, room=sid)

        socketio.start_background_task(_job)
