"""The two schedule formats the plugin reads, brought into one shape.

* Pretalx / frab ``schedule.json``: talks nested as ``schedule.conference.days[].rooms{name: [talk]}``.
* c3voc "schedule v2" (served by the CCC's Hub, ``schedule.v2.json``): a flat ``schedule.events`` list, rooms and
  tracks listed once in ``schedule.conference``. https://c3voc.de/schedule/schema2.json

The renderer only knows the first shape, so :func:`normalize` converts the second into it. A source is told apart by
its data, not by a setting.
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo

#: Events in one of these states take place (a missing state means CONFIRMED).
_SHOWN_STATES = {'', 'CONFIRMED', 'ACCEPTED', 'DELAYED'}


def is_v2(data) -> bool:
    schedule = data.get('schedule') if isinstance(data, dict) else None
    return (isinstance(schedule, dict) and isinstance(schedule.get('events'), list)
            and isinstance(schedule.get('conference'), dict))


def normalize(data):
    """*data* in the Pretalx shape. Anything that is not schedule v2 is returned as it is."""
    if not is_v2(data):
        return data
    conference = data['schedule']['conference']
    rooms = _dicts(conference.get('rooms'))
    room_names = {r.get('guid'): r.get('name') for r in rooms if r.get('guid')}
    tracks = [_track(t) for t in _dicts(conference.get('tracks'))]
    track_names = {t.get('slug'): t['name'] for t in tracks if t.get('slug')}

    # In the conference's order of rooms; a room only an event knows about comes after them.
    by_room = {r['name']: [] for r in rooms if r.get('name')}
    for event in _dicts(data['schedule']['events']):
        if str(event.get('state') or '').upper() not in _SHOWN_STATES:
            continue
        if str(event.get('type') or '').upper() in ('BREAK', 'META'):
            continue
        ref = event.get('room') if isinstance(event.get('room'), dict) else {}
        room = str(room_names.get(ref.get('guid')) or ref.get('name') or '')
        talk = _talk(event, room, track_names)
        if talk:
            by_room.setdefault(room, []).append(talk)

    zone = str((conference.get('timeZone') or {}).get('name') or '')
    return {'schedule': {'conference': {
        'title': conference.get('title', ''),
        'start': _local_date(conference.get('start'), zone),
        'time_zone_name': zone,
        'tracks': tracks,
        'days': [{'rooms': {name: talks for name, talks in by_room.items() if talks}}],
    }}}


def _dicts(value) -> list:
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def _text(value, preferred: str = '') -> str:
    """A plain string, or of a ``{language: text}`` map the preferred language, else English, else any."""
    if isinstance(value, dict):
        for language in (preferred, 'en', *value):
            if value.get(language):
                return str(value[language])
        return ''
    return str(value or '')


def _track(track: dict) -> dict:
    colors = track.get('colors') if isinstance(track.get('colors'), dict) else {}
    return {'name': str(track.get('name') or track.get('slug') or ''), 'slug': str(track.get('slug') or ''),
            'color': str(colors.get('light') or colors.get('dark') or '')}


def _duration(start: str, end) -> str:
    """'H:MM' between two ISO times, '' if that cannot be said."""
    try:
        seconds = (datetime.fromisoformat(str(end)) - datetime.fromisoformat(start)).total_seconds()
    except (ValueError, TypeError):
        return ''
    if seconds < 0:
        return ''
    hours, minutes = divmod(int(seconds // 60), 60)
    return f'{hours}:{minutes:02d}'


def _talk(event: dict, room: str, track_names: dict):
    start = str(event.get('start') or '')
    if not start:
        return None          # not scheduled
    languages = [str(x) for x in (event.get('languages') or [])]
    language = languages[0] if languages else ''       # texts in the language the talk is held in
    track = event.get('track') if isinstance(event.get('track'), dict) else {}
    return {
        'guid': event.get('guid', ''),
        'code': event.get('code', ''),
        'type': event.get('type', ''),
        'title': _text(event.get('title'), language),
        'subtitle': _text(event.get('subtitle'), language),
        'abstract': _text(event.get('abstract'), language),
        'description': _text(event.get('description'), language),
        'date': start,
        'duration': _duration(start, event.get('end')),
        'room': room,
        'track': track_names.get(track.get('slug'), str(track.get('slug') or '')),
        'persons': [{'public_name': str(p.get('name') or '')} for p in _dicts(event.get('participants'))
                    if p.get('name')],
        'language': ', '.join(languages),
        'url': event.get('url', ''),
    }


def _local_date(value, zone: str) -> str:
    """The date of an ISO time in the conference's time zone, as ``YYYY-MM-DD``."""
    try:
        moment = datetime.fromisoformat(str(value))
        if zone and moment.tzinfo:
            moment = moment.astimezone(ZoneInfo(zone))
        return moment.date().isoformat()
    except (ValueError, TypeError, LookupError, OSError):
        return str(value or '')[:10]
