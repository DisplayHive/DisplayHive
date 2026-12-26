"""Departures: the next departures of one stop from a Transitous API source.

The plugin brings its field handler (``departures``) and its API adapter (``transitous``): the address of a source is
``https://api.transitous.org/api/v1/stoptimes?stopId=<id>&n=<count>``; the core fetches and caches it, the handler only
reads the cache. Times in the answer are UTC and are shown in the stop's own time zone.
"""

import json
from datetime import datetime, timedelta
from html import escape as _html_escape
from zoneinfo import ZoneInfo

from markupsafe import Markup

from application.apisources.adapters import ApiAdapter
from application.apisources.service import read_cache
from application.core.timeutil import utcnow
from application.plugins.handlers import FieldHandler, RenderContext

DEFAULT_LINECOUNT = 8
DEFAULT_ZONE = 'Europe/Berlin'


class TransitousAdapter(ApiAdapter):
    id = 'transitous'
    label = 'Transitous departures'
    description = 'The next departures of one stop from the Transitous API (stoptimes).'
    url_example = 'https://api.transitous.org/api/v1/stoptimes?stopId=de-DELFI_000011225906&n=20'

    def validate(self, data):
        if not isinstance(data, dict) or not isinstance(data.get('stopTimes'), list):
            raise ValueError('This does not look like Transitous departures (no stopTimes in the answer)')


def _parse(value):
    try:
        return datetime.fromisoformat(str(value))
    except ValueError:
        return None


def _zone(name):
    try:
        return ZoneInfo(name or DEFAULT_ZONE)
    except Exception:
        return ZoneInfo(DEFAULT_ZONE)


def render_departures(data, now, linecount=DEFAULT_LINECOUNT, empty_text='') -> str:
    """The departures in *data* (a Transitous ``stoptimes`` answer) that have not left yet at *now*, as an HTML table."""
    rows = []
    zone = _zone(((data or {}).get('place') or {}).get('tz'))
    for entry in (data or {}).get('stopTimes') or []:
        place = entry.get('place') or {}
        departure = _parse(place.get('departure') or place.get('scheduledDeparture'))
        if departure is None or departure < now:
            continue
        scheduled = _parse(place.get('scheduledDeparture')) or departure
        cancelled = bool(entry.get('cancelled') or entry.get('tripCancelled') or place.get('cancelled'))
        late = round((departure - scheduled) / timedelta(minutes=1)) if entry.get('realTime') else 0
        rows.append((departure, entry, scheduled.astimezone(zone), late, cancelled))
    rows.sort(key=lambda r: r[0])
    if not rows:
        return f'<div class="dh-departures-empty">{_html_escape(empty_text)}</div>' if empty_text else ''
    parts = ['<table class="dh-departures"><tbody>']
    for _, entry, scheduled, late, cancelled in rows[:max(1, linecount)]:
        cls = ' class="dh-departure-cancelled"' if cancelled else ''
        delay = f' <span class="dh-departure-delay">+{late}</span>' if late > 0 and not cancelled else ''
        parts.append(
            f'<tr{cls}><td class="dh-departure-line">{_html_escape(str(entry.get("routeShortName") or entry.get("displayName") or ""))}</td>'
            f'<td class="dh-departure-headsign">{_html_escape(str(entry.get("headsign") or ""))}</td>'
            f'<td class="dh-departure-time">{scheduled:%H:%M}{delay}</td></tr>'
        )
    parts.append('</tbody></table>')
    return ''.join(parts)


class Handler(FieldHandler):
    id = 'departures'
    refresh_after_show = True        # live data: the screen asks for a fresh render after each display

    def api_source_id(self, values, field_name):
        try:
            return int(str(values.get(field_name, '')).strip())
        except ValueError:
            return None

    def render(self, rc: RenderContext):
        data = read_cache(rc.db, rc.value) if rc.db is not None else None
        try:
            linecount = int(rc.option('linecount', DEFAULT_LINECOUNT))
        except (TypeError, ValueError):
            linecount = DEFAULT_LINECOUNT
        return Markup(render_departures(data, utcnow(), linecount, str(rc.option('empty_text', '')).strip()))

    def default_values(self, packed: str) -> dict:
        try:
            parsed = json.loads(packed)
            if not isinstance(parsed, dict):
                raise ValueError
        except (ValueError, TypeError):
            return {'default': packed, 'default__linecount': DEFAULT_LINECOUNT, 'default__empty_text': ''}
        return {
            'default': parsed.get('source', ''),
            'default__linecount': parsed.get('linecount', DEFAULT_LINECOUNT),
            'default__empty_text': parsed.get('empty_text', ''),
        }


def register(api):
    api.fieldhandlers.add(Handler())
    api.apiadapters.add(TransitousAdapter())
