"""Fetching, caching and polling API sources, and rendering the content that shows them again.

The field handlers only read the cache (:func:`read_cache`); every request to an API happens here, in the background
or when an administrator adds a source, and goes through ``application.security.net``.
"""

import json
import logging
import threading
from datetime import datetime, timedelta, timezone

from application.apisources.adapters import get_adapter
from application.core import version
from application.core.timeutil import utcnow, utcnow_naive
from application.models import ApiCache, ApiSource
from application.plugins.handlers import FieldHandler
from application.plugins.registry import registry
from application.security import net

logger = logging.getLogger(__name__)

USER_AGENT = f'DisplayHive/{version.release()} (+https://github.com/DisplayHive/DisplayHive)'   # some APIs (Transitous) refuse generic ones
POLL_EVERY_SECONDS = 10
MIN_INTERVAL = 30
EVENT_SOURCES = 'displayhive:admin:apisources:stc:sources'


class FetchFailed(Exception):
    """The address could not be fetched or its answer is not what the adapter expects. ``str(e)`` is shown to admins;
    ``blocked`` is set for an address DisplayHive never fetches (see application/security/net.py)."""

    def __init__(self, message: str, blocked: bool = False):
        super().__init__(message)
        self.blocked = blocked


def _utc(dt):
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def source_to_dict(source: ApiSource) -> dict:
    next_fetch = None
    if source.polling_enabled and source.polling_interval:
        last = _utc(source.last_success or source.last_failure)
        next_fetch = (utcnow() if last is None else last + timedelta(seconds=source.polling_interval)).isoformat()
    return {
        'id': source.id, 'name': source.name, 'adapter': source.adapter, 'url': source.url,
        'polling_enabled': source.polling_enabled, 'polling_interval': source.polling_interval,
        'last_success': _utc(source.last_success).isoformat() if source.last_success else None,
        'last_failure': _utc(source.last_failure).isoformat() if source.last_failure else None,
        'last_error': source.last_error or '', 'is_valid': source.is_valid, 'next_fetch': next_fetch,
        'has_cache': source.cache is not None,
    }


def read_cache(db, source_id):
    """The decoded last good answer of source *source_id*, or ``None`` (unknown source, nothing fetched, unreadable)."""
    try:
        sid = int(source_id)
    except (TypeError, ValueError):
        return None
    cache = db.session.execute(db.select(ApiCache).where(ApiCache.source_id == sid)).scalar_one_or_none()
    if cache is None:
        return None
    try:
        return json.loads(cache.cached_json)
    except ValueError:
        return None


def download(adapter_id: str, url: str, timeout: int = 15):
    """Fetch *url* and check the answer with the adapter; returns the decoded JSON or raises :class:`FetchFailed`."""
    try:
        response = net.get(url, timeout=timeout, headers={'User-Agent': USER_AGENT})
        response.raise_for_status()
        data = response.json()
    except net.OutboundBlocked as exc:
        raise FetchFailed(str(exc), blocked=True) from None
    except ValueError:
        raise FetchFailed('The answer is not JSON') from None
    except Exception as exc:
        logger.debug('Fetching %s failed', url, exc_info=True)
        raise FetchFailed(f'Could not fetch the address ({type(exc).__name__})') from None
    try:
        get_adapter(adapter_id).validate(data)
    except ValueError as exc:
        raise FetchFailed(str(exc) or 'The answer is not what this kind of API sends') from None
    return data


def store_result(db, source: ApiSource, data) -> None:
    """Keep *data* as the last good answer of *source* (the caller commits)."""
    now = utcnow_naive()
    source.last_success, source.is_valid, source.last_error = now, True, ''
    if source.cache:
        source.cache.cached_json, source.cache.fetched_at = json.dumps(data), now
    else:
        db.session.add(ApiCache(source_id=source.id, cached_json=json.dumps(data), fetched_at=now))


def store_failure(source: ApiSource, message: str) -> None:
    source.last_failure, source.last_error = utcnow_naive(), message[:500]


def push_sources(app, db, socketio) -> None:
    """Tell every connected admin the current list of sources."""
    try:
        with app.app_context():
            rows = db.session.execute(db.select(ApiSource).order_by(ApiSource.id)).scalars().all()
            socketio.emit(EVENT_SOURCES, {'sources': [source_to_dict(s) for s in rows]}, room='admins')
    except Exception:
        logger.exception('Failed to push the API sources')


# ── Content that shows a source ───────────────────────────────────────────────

def _source_handlers() -> set:
    """Ids of the loaded field handlers that show API data."""
    return {hid for hid in registry.fieldhandler_ids()
            if type(registry.fieldhandler(hid)).api_source_id is not FieldHandler.api_source_id}


def elements_using(db, source_id=None) -> list:
    """Ids of the content elements with a field that shows *source_id* (or any source when it is ``None``)."""
    from application.models import ContentElement, TagConfig
    handlers = _source_handlers()
    if not handlers:
        return []
    fields: dict = {}
    for tc in db.session.execute(db.select(TagConfig).where(TagConfig.field_handler.in_(handlers))).scalars().all():
        fields.setdefault(tc.contenttype_id, []).append((tc.field_name, registry.fieldhandler(tc.field_handler)))
    if not fields:
        return []
    found = []
    for element in db.session.execute(
        db.select(ContentElement).where(ContentElement.contenttype_id.in_(list(fields)))
    ).scalars().all():
        if source_id is None:
            found.append(element.id)
            continue
        try:
            stored = json.loads(element.serialized_input or '{}')
        except ValueError:
            continue
        if any(handler.api_source_id(stored, name) == source_id for name, handler in fields[element.contenttype_id]):
            found.append(element.id)
    return found


def refresh_content(app, db, socketio, source_id=None) -> None:
    """Render again every content element that shows *source_id* (or any source) and push it to the screens."""
    from application.admin.content.helper import render_content_fields
    from application.models import ContentElement
    from application.socketio_handlers.upd_content import send_upd_content
    try:
        with app.app_context():
            affected = elements_using(db, source_id)
            for content_id in affected:
                try:
                    element = db.session.get(ContentElement, content_id)
                    if not element:
                        continue
                    tagconfigs = getattr(element.contenttype, 'tagconfigs', None) or []
                    rendered = render_content_fields(tagconfigs, element.serialized_input or '{}', db=db)
                    element.html = json.dumps(rendered, ensure_ascii=False)
                    db.session.add(element)
                except Exception:
                    logger.exception('Failed to render content element %s again', content_id)
            if affected:
                db.session.commit()
                send_upd_content(socketio, db, content_ids=affected)
                logger.info('Rendered %s content item(s) again (API source %s)', len(affected), source_id)
    except Exception:
        logger.exception('Failed to refresh the content of API source %s', source_id)
        try:
            db.session.rollback()
        except Exception:
            logger.debug('Rollback after a failed refresh failed too', exc_info=True)


# ── Fetching and polling ──────────────────────────────────────────────────────

def fetch_source(app, db, socketio, source_id) -> None:
    """Fetch one source; keep the answer or the reason it failed, tell the admins and render its content again."""
    with app.app_context():
        source = db.session.get(ApiSource, source_id)
        if not source:
            return
        adapter_id, url = source.adapter, source.url     # read before the request, so no session is held during it
        db.session.rollback()
    error, data = '', None
    try:
        data = download(adapter_id, url)
    except FetchFailed as exc:
        error = str(exc)
        logger.warning('API source %s (%s) was not fetched: %s', source_id, url, error)
    with app.app_context():
        try:
            source = db.session.get(ApiSource, source_id)
            if not source:
                return
            if error:
                store_failure(source, error)
            else:
                store_result(db, source, data)
            db.session.commit()
        except Exception:
            logger.exception('Failed to keep the fetch result of API source %s', source_id)
            db.session.rollback()
            return
    push_sources(app, db, socketio)
    if not error:
        refresh_content(app, db, socketio, source_id)


def due_sources(db, now=None) -> list:
    now = now or utcnow()
    due = []
    for s in db.session.execute(db.select(ApiSource).where(ApiSource.polling_enabled == True)).scalars().all():  # noqa: E712
        last = _utc(s.last_success or s.last_failure)
        if last is None or (now - last).total_seconds() >= max(MIN_INTERVAL, s.polling_interval or 0):
            due.append(s.id)
    return due


def polling_loop(app, db, socketio, stop: threading.Event = None) -> None:
    stop = stop or threading.Event()
    while not stop.is_set():
        socketio.sleep(POLL_EVERY_SECONDS)
        if stop.is_set():
            break
        try:
            with app.app_context():
                due = due_sources(db)
        except Exception:
            logger.exception('API source polling: could not read the sources to fetch')
            try:
                with app.app_context():
                    db.session.rollback()
            except Exception:
                logger.debug('Rollback after a failed poll failed too', exc_info=True)
            continue
        for source_id in due:
            socketio.start_background_task(fetch_source, app, db, socketio, source_id)


def start_polling(app, db, socketio) -> None:
    if app.config.get('PLUGIN_BACKGROUND_JOBS', True):
        socketio.start_background_task(polling_loop, app, db, socketio)
