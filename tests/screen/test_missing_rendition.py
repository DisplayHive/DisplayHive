"""A screen reports a missing smaller copy of an uploaded image: the server renders it again (socketio_handlers/renditions.py)."""

import os
import time

import pytest
from PIL import Image

from application.socketio_handlers import renditions as handler
from application.security.auth import create_token

EVENT = 'displayhive:screen:cts:missing_rendition'


@pytest.fixture()
def media(flask_app):
    root = flask_app.app.config['MEDIA_FOLDER']
    renditions = flask_app.app.config['MEDIA_RENDITIONS_FOLDER']
    os.makedirs(root, exist_ok=True)
    name = 'rendition-test-big.png'
    path = os.path.join(root, name)
    Image.new('RGB', (2400, 1200), 'blue').save(path)             # long edge 2400: an FHD copy exists, a 4K one does not
    fhd = os.path.join(renditions, 'fhd', name)
    handler._attempted.clear()
    yield name, path, fhd
    for p in (path, fhd):
        if os.path.exists(p):
            os.remove(p)
    handler._attempted.clear()


def test_the_address_must_name_a_file_inside_the_media_folder(flask_app, media):
    name, _path, _fhd = media
    root = flask_app.app.config['MEDIA_FOLDER']
    assert handler.media_rel_from_url(f'/static/media/{name}', root) == name
    assert handler.media_rel_from_url(f'https://example.org/static/media/{name}?v=2', root) == name
    for bad in ('/static/media/../../etc/passwd', '/static/media/nope.png', '/static/other/x.png', '/static/media/', '',
                None, 5, '/static/media/' + 'a' * 2000):
        assert handler.media_rel_from_url(bad, root) is None, bad


def test_a_file_is_tried_once_an_hour():
    assert handler.should_try('a.png', now=1000.0) is True
    assert handler.should_try('a.png', now=1000.0 + 60) is False
    assert handler.should_try('b.png', now=1000.0 + 60) is True
    assert handler.should_try('a.png', now=1000.0 + handler.RETRY_AFTER_SECONDS + 1) is True


def _client(flask_app, make_user):
    client = flask_app.socketio.test_client(flask_app.app, auth={'token': create_token(flask_app.app, make_user())})
    client.get_received()
    return client


def _wait_for(path, seconds=10):
    deadline = time.time() + seconds
    while time.time() < deadline and not os.path.exists(path):
        time.sleep(0.1)
    return os.path.exists(path)


def test_a_screen_gets_its_missing_rendition_rendered_and_is_told(flask_app, media, make_user, monkeypatch):
    name, _path, fhd = media
    monkeypatch.setattr(handler, 'is_device', lambda sid: True)          # this connection plays a screen
    client = _client(flask_app, make_user)
    assert not os.path.exists(fhd)
    client.emit(EVENT, {'url': f'/static/media/{name}'})
    assert _wait_for(fhd)
    told = [e for e in client.get_received() if e['name'] == 'displayhive:screen:stc:rendition_ready']
    assert told and told[0]['args'][0] == {'url': f'/static/media/{name}'}


def test_only_screens_can_ask_and_only_for_files_that_exist(flask_app, media, make_user, monkeypatch):
    name, _path, fhd = media
    client = _client(flask_app, make_user)
    client.emit(EVENT, {'url': f'/static/media/{name}'})                   # an admin, not a screen: ignored
    time.sleep(0.5)
    assert not os.path.exists(fhd)
    monkeypatch.setattr(handler, 'is_device', lambda sid: True)
    client.emit(EVENT, {'url': '/static/media/../../etc/passwd'})
    client.emit(EVENT, 'nonsense')
    client.emit(EVENT, {'url': '/static/media/does-not-exist.png'})
    time.sleep(0.5)
    assert handler._attempted == {}                                        # nothing even counted as an attempt


def test_a_second_request_within_the_hour_does_nothing(flask_app, media, make_user, monkeypatch):
    name, _path, fhd = media
    monkeypatch.setattr(handler, 'is_device', lambda sid: True)
    client = _client(flask_app, make_user)
    client.emit(EVENT, {'url': f'/static/media/{name}'})
    assert _wait_for(fhd)
    os.remove(fhd)
    client.emit(EVENT, {'url': f'/static/media/{name}'})
    time.sleep(0.7)
    assert not os.path.exists(fhd)                                         # throttled: not rendered again so soon
