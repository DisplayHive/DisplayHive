"""The departures plugin (plugins/displayhive.departures/): Transitous answers shown as a table."""

import importlib.util
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parents[2] / 'plugins' / 'displayhive.departures' / 'backend' / '__init__.py'


@pytest.fixture(scope='module')
def departures():
    spec = importlib.util.spec_from_file_location('dh_test_departures', PLUGIN)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _entry(line, headsign, scheduled, departure=None, real_time=False, cancelled=False):
    return {'routeShortName': line, 'headsign': headsign, 'realTime': real_time, 'cancelled': cancelled,
            'place': {'scheduledDeparture': scheduled, 'departure': departure or scheduled}}


NOW = datetime(2026, 10, 20, 14, 30, tzinfo=timezone.utc)
DATA = {'place': {'tz': 'Europe/Berlin'}, 'stopTimes': [
    _entry('485', 'Wirges <b>', '2026-10-20T15:12:00Z', '2026-10-20T15:15:00Z', real_time=True),
    _entry('425', 'Montabaur', '2026-10-20T14:44:00Z'),
    _entry('425', 'Past', '2026-10-20T14:10:00Z'),
    _entry('425', 'Cancelled', '2026-10-20T16:00:00Z', cancelled=True),
]}


def test_the_departures_are_sorted_escaped_and_shown_in_the_stops_time_zone(departures):
    html = departures.render_departures(DATA, NOW)
    assert html.index('Montabaur') < html.index('Wirges')
    assert 'Wirges &lt;b&gt;' in html and '<b>' not in html
    assert '<td class="dh-departure-time">16:44</td>' in html            # 14:44 UTC is 16:44 in Berlin (CEST)
    assert '16:12 <span class="dh-departure-delay">+3</span>' not in html
    assert '17:12 <span class="dh-departure-delay">+3</span>' in html    # scheduled time plus the delay
    assert 'Past' not in html
    assert '<tr class="dh-departure-cancelled">' in html


def test_the_line_count_limits_the_rows(departures):
    assert departures.render_departures(DATA, NOW, linecount=1).count('<tr') == 1


def test_nothing_to_show_gives_the_empty_text_or_nothing(departures):
    assert departures.render_departures(None, NOW) == ''
    assert departures.render_departures({'stopTimes': []}, NOW, empty_text='None <x>') == (
        '<div class="dh-departures-empty">None &lt;x&gt;</div>')


def test_the_adapter_checks_the_answer(departures):
    adapter = departures.TransitousAdapter()
    adapter.validate({'stopTimes': []})
    with pytest.raises(ValueError):
        adapter.validate({'schedule': {}})


def test_the_packed_default_is_translated(departures):
    handler = departures.Handler()
    assert handler.default_values('{"source": "3", "linecount": 5, "empty_text": "x"}') == {
        'default': '3', 'default__linecount': 5, 'default__empty_text': 'x'}
    assert handler.default_values('7')['default'] == '7'
    assert handler.api_source_id({'f': '12'}, 'f') == 12 and handler.api_source_id({'f': ''}, 'f') is None


def test_an_api_source_is_fetched_with_the_displayhive_user_agent(monkeypatch):
    """Transitous answers 403 to a generic python-requests agent."""
    from application.apisources import service
    seen = {}

    class Response:
        def raise_for_status(self): pass
        def json(self): return {'stopTimes': []}

    monkeypatch.setattr(service.net, 'get', lambda url, **kw: seen.update(kw) or Response())
    service.download('generic', 'https://api.transitous.org/api/v1/stoptimes?stopId=x')
    assert seen['headers']['User-Agent'].startswith('DisplayHive/')
