"""The Pretalx page's server side: the display texts and times, and the rooms of a schedule.

The page talks to the plugin through the plugin dispatcher (``displayhive:plugin:call`` with this plugin's
id and one of the event names below); what the server pushes arrives as
``displayhive:plugin:displayhive.pretalx:stc:<name>``.

The API addresses and their fetching are not here: a Pretalx schedule is an API source of the core (the
"API sources" page, application/apisources/); this plugin only says what a Pretalx answer looks like.
"""

import logging

from application.apisources.service import read_cache, refresh_content
from .formats import normalize
from application.socketio_handlers.actions import Fail, ok

from .models import load_models

logger = logging.getLogger(__name__)

PLUGIN_ID = 'displayhive.pretalx'
PAGE_RIGHT = 'displayhive.pretalx.page'
MANAGE_RIGHT = 'displayhive.pretalx.manage'


def _settings_to_dict(obj):
    return {
        'time_format': obj.time_format,
        'end_of_day': obj.end_of_day,
        'no_session_text': obj.no_session_text,
        'coming_up_text': obj.coming_up_text,
        'invalid_data_text': obj.invalid_data_text,
        'sim_datetime': obj.sim_datetime or '',
    }


def register_events(api):
    from application.plugins import host

    def db():
        return host.db()

    def pushed(name):
        return f'displayhive:plugin:{PLUGIN_ID}:stc:{name}'

    def get_or_create_settings():
        obj = db().session.execute(db().select(load_models().PretalxSettings)).scalar_one_or_none()
        if obj is None:
            obj = load_models().PretalxSettings()
            db().session.add(obj)
            db().session.flush()
        return obj

    def push_settings():
        try:
            api.emit_admins(pushed('settings'), {'settings': _settings_to_dict(get_or_create_settings())})
        except Exception:
            logger.exception('Failed to push the Pretalx settings')

    @api.events.on('get_settings')
    def get_settings(data=None):
        api.require(PAGE_RIGHT)
        return ok(settings=_settings_to_dict(get_or_create_settings()))

    @api.events.on('save_settings')
    def save_settings(data=None):
        api.require(MANAGE_RIGHT)
        if not data or not isinstance(data, dict):
            raise Fail('Invalid payload')
        obj = get_or_create_settings()
        if 'time_format' in data:
            obj.time_format = (data['time_format'] or 'HH:mm').strip()
        if 'end_of_day' in data:
            obj.end_of_day = (data['end_of_day'] or '23:59').strip()
        for key in ('no_session_text', 'coming_up_text', 'invalid_data_text'):
            if key in data:
                setattr(obj, key, (data[key] or '').strip())
        sim_changed = False
        if 'sim_datetime' in data:
            new_sim = (data['sim_datetime'] or '').strip() or None
            sim_changed = new_sim != obj.sim_datetime
            obj.sim_datetime = new_sim
        db().session.commit()
        push_settings()
        if sim_changed:
            host.socketio().start_background_task(refresh_content, host.app(), db(), host.socketio())
        return ok()

    @api.events.on('get_rooms')
    def get_rooms(data=None):
        api.require(PAGE_RIGHT)
        source_id = (data or {}).get('id') if isinstance(data, dict) else None
        cached = normalize(read_cache(db(), source_id)) if source_id else None
        if not isinstance(cached, dict):
            return ok(rooms=[])
        rooms: set[str] = set()
        for day in cached.get('schedule', {}).get('conference', {}).get('days', []):
            rooms.update(day.get('rooms', {}).keys())
        return ok(rooms=sorted(rooms))
