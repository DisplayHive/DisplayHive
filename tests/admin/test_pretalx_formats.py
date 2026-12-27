"""The plugin reads Pretalx schedules and c3voc schedule v2 (CCC Hub); v2 is converted into the Pretalx shape."""

import importlib.util
from pathlib import Path

import pytest

BACKEND = Path(__file__).parents[2] / 'plugins' / 'displayhive.pretalx' / 'backend'


def _load(name):
    spec = importlib.util.spec_from_file_location(f'pretalx_{name}_under_test', BACKEND / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope='module')
def formats():
    return _load('formats')


@pytest.fixture(scope='module')
def render():
    return _load('render')


def _event(title, start, end, room='g1', **more):
    return {'type': 'TALK', 'guid': title, 'title': title, 'start': start, 'end': end, 'room': {'guid': room},
            'track': {'slug': 'sec'}, 'languages': ['de'], 'abstract': {'en': 'English', 'de': 'Deutsch'},
            'participants': [{'role': 'SPEAKER', 'name': 'Ada'}], **more}


def _v2(*events):
    return {'schedule': {'events': list(events), 'conference': {
        'title': 'C', 'start': '2026-12-26T23:30:00+00:00', 'timeZone': {'name': 'Europe/Berlin'},
        'rooms': [{'name': 'one', 'guid': 'g1'}, {'name': 'two', 'guid': 'g2'}],
        'tracks': [{'name': 'Security', 'slug': 'sec', 'colors': {'light': '#c892d6', 'dark': '#000000'}}],
    }}}


def _table(render, data, **kwargs):
    kwargs.setdefault('roomname', '')
    kwargs.setdefault('linecount', 10)
    kwargs.setdefault('sim_datetime', '2026-12-27T11:00:00')
    return render._render_pretalx_table(data, **kwargs)


def test_a_pretalx_schedule_is_left_as_it_is(formats):
    data = {'schedule': {'conference': {'days': [{'rooms': {}}]}}}
    assert formats.normalize(data) is data
    assert formats.normalize({}) == {} and formats.normalize(None) is None


def test_v2_becomes_the_pretalx_shape(formats):
    data = formats.normalize(_v2(_event('A', '2026-12-27T11:00:00+01:00', '2026-12-27T12:15:00+01:00')))
    conference = data['schedule']['conference']
    assert (conference['start'], conference['time_zone_name']) == ('2026-12-27', 'Europe/Berlin')
    assert conference['tracks'] == [{'name': 'Security', 'slug': 'sec', 'color': '#c892d6'}]
    [talk] = conference['days'][0]['rooms']['one']
    assert (talk['duration'], talk['track'], talk['abstract']) == ('1:15', 'Security', 'Deutsch')
    assert talk['persons'] == [{'public_name': 'Ada'}]


def test_cancelled_sessions_breaks_and_unscheduled_ones_are_left_out(formats):
    start, end = '2026-12-27T11:00:00+01:00', '2026-12-27T12:00:00+01:00'
    data = formats.normalize(_v2(
        _event('kept', start, end, state='CONFIRMED'), _event('gone', start, end, state='CANCELED'),
        _event('pause', start, end, type='BREAK'), _event('someday', None, None)))
    assert [t['title'] for t in data['schedule']['conference']['days'][0]['rooms']['one']] == ['kept']


def test_the_table_types_render_from_v2(formats, render):
    data = formats.normalize(_v2(
        _event('Running', '2026-12-27T10:30:00+01:00', '2026-12-27T11:30:00+01:00'),
        _event('Next', '2026-12-27T12:00:00+01:00', '2026-12-27T13:00:00+01:00', room='g2')))
    fields = 'date|Start,title|Title,person|Who,color|C'

    listed = _table(render, data, fields_config=fields)
    assert listed.index('Running') < listed.index('Next')
    assert '10:30' in listed and 'Ada' in listed and '--pt-color:#c892d6;' in listed
    assert 'Next' not in _table(render, data, display_type='current')
    assert 'Running' not in _table(render, data, display_type='coming_up')
    assert 'Running' not in _table(render, data, roomname='two')
    assert 'Day 1' in _table(render, data, display_type='eventday')
    assert 'Security' in _table(render, data, display_type='tracklist')


def test_columns_take_a_width_and_nowrap(formats, render):
    data = formats.normalize(_v2(_event('Running', '2026-12-27T10:30:00+01:00', '2026-12-27T11:30:00+01:00')))
    html = _table(render, data, fields_config='date|Start|8vw|nowrap,title|Title|30.5vh,person|Who|nowrap,color|C|1vw',
                  display_author=True)
    assert '<th style="width:8vw;white-space:nowrap;">Start</th>' in html
    assert '<td class="pt-date" rowspan="2" style="width:8vw;white-space:nowrap;">' in html
    assert '<td class="pt-title" style="width:30.5vh;">Running</td>' in html
    assert '<td class="pt-author" style="white-space:nowrap;">Ada</td>' in html
    assert 'style="--pt-color:#c892d6;width:1vw;"' in html

    plain = _table(render, data, fields_config='date|Start,title|Title')
    assert '<th>Start</th>' in plain and 'style=' not in plain
    # Only a plain number with vw or vh is a width; anything else stays part of the header.
    assert '<th>A|1px;color:red</th>' in _table(render, data, fields_config='title|A|1px;color:red')

    for layout in ('list', 'row'):
        tracks = _table(render, data, display_type='tracklist', tracklist_layout=layout,
                        tracklist_columns='name|Name|20vw|nowrap')
        assert '<td class="pt-name" style="width:20vw;white-space:nowrap;">Security</td>' in tracks
