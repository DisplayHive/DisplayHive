"""What comes from the Pretalx server must not add CSS or markup to the table the screen shows."""

import importlib.util
from pathlib import Path

import pytest

RENDER = Path(__file__).parents[2] / 'plugins' / 'displayhive.pretalx' / 'backend' / 'render.py'


@pytest.fixture(scope='module')
def render():
    spec = importlib.util.spec_from_file_location('pretalx_render_under_test', RENDER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_only_plain_css_colours_are_let_through(render):
    for good in ('#ff0000', '#f00', 'red', 'rgb(1, 2, 3)', 'hsl(120, 50%, 50%)'):
        assert render._css_color(good) == good
    for bad in ('red;background:url(//evil)', 'x" onclick="1', '<b>', 'url(//evil)', '', None, '#12', 'var(--x)'):
        assert render._css_color(bad) == '', bad


def test_a_track_colour_with_extra_css_leaves_no_trace_in_the_table(render):
    tracks = [{'name': 'A', 'color': 'blue;position:fixed'}, {'name': 'B', 'color': '#00ff00'}]
    data = {'schedule': {'conference': {'tracks': tracks}}}
    html = render._render_pretalx_tracklist(data, 'name|Name,color|Color', 'list')
    assert 'position:fixed' not in html
    assert '--pt-color:;' in html and '--pt-color:#00ff00;' in html
