"""API sources: the generic layer that fetches, caches and polls the JSON APIs content shows data from."""

import json
from datetime import timedelta

import pytest

from application.apisources import adapters, service
from application.core.timeutil import utcnow_naive
from application.models import ApiCache, ApiSource
from application.plugins import loader
from application.plugins.registry import registry
from application.security import net
from application.security.auth import create_token


class FakeResponse:
    def __init__(self, payload=None, bad_json=False):
        self.payload, self.bad_json = payload, bad_json

    def raise_for_status(self):
        pass

    def json(self):
        if self.bad_json:
            raise ValueError('no json')
        return self.payload


@pytest.fixture()
def answer(monkeypatch):
    """Whatever ``net.get`` should answer; ``answer.set(payload)`` / ``answer.error(exc)``."""
    state = {'response': FakeResponse({'ok': True}), 'exc': None, 'urls': []}

    def fake_get(url, **kwargs):
        state['urls'].append(url)
        if state['exc']:
            raise state['exc']
        return state['response']

    monkeypatch.setattr(net, 'get', fake_get)

    class Control:
        urls = state['urls']

        @staticmethod
        def set(payload=None, bad_json=False):
            state['response'], state['exc'] = FakeResponse(payload, bad_json), None

        @staticmethod
        def error(exc):
            state['exc'] = exc
    return Control


@pytest.fixture()
def pretalx_on(flask_app, db_session):
    loader.set_enabled(flask_app.db, 'displayhive.pretalx', True, host_version='1.0.0')
    yield
    loader.unload('displayhive.pretalx')


@pytest.fixture()
def make_contenttype_with_field(db_session):
    """Factory: a content type with one field of *handler* and a content element holding *value*; returns the element id."""
    from application.models import ContentContainer, ContentElement, Contenttype, Layout, TagConfig
    layout = Layout(name='api-layout')
    container = ContentContainer(name='api-container', order=1)
    db_session.add_all([layout, container])
    db_session.flush()
    count = [0]

    def make(handler, value):
        count[0] += 1
        ct = Contenttype(name=f'api-ct-{count[0]}', layout_id=layout.id)
        db_session.add(ct)
        db_session.flush()
        db_session.add(TagConfig(contenttype_id=ct.id, field_name='f', field_handler=handler,
                                 contentcontainer_id=container.id, order=0))
        element = ContentElement(title=f'api-{count[0]}', html='STALE', duration=5, active=True,
                                 serialized_input=json.dumps({'f': value}), contenttype_id=ct.id)
        db_session.add(element)
        db_session.commit()
        return element.id
    return make


def add_source(db_session, **kw):
    source = ApiSource(**{'name': 'S', 'adapter': 'generic', 'url': 'https://api.example/x', **kw})
    db_session.add(source)
    db_session.commit()
    return source


# --- adapters ---------------------------------------------------------------------------------------

def test_the_generic_adapter_is_always_there_and_plugins_add_theirs(pretalx_on):
    assert [a['id'] for a in adapters.adapter_choices()][:2] == ['generic', 'pretalx']
    assert adapters.get_adapter('pretalx').label == 'Conference schedule'


def test_a_source_of_an_adapter_whose_plugin_is_off_is_read_as_plain_json(flask_app):
    assert adapters.get_adapter('weatherstation') is adapters.get_adapter('generic')
    assert 'pretalx' not in {a['id'] for a in adapters.adapter_choices()}


def test_an_adapter_rejects_an_answer_that_is_not_its_api(pretalx_on, answer):
    answer.set({'unrelated': 1})
    with pytest.raises(service.FetchFailed, match='conference schedule'):
        service.download('pretalx', 'https://x')
    answer.set({'schedule': {'conference': {'days': []}}})
    assert service.download('pretalx', 'https://x')['schedule']


def test_download_names_what_went_wrong(answer):
    answer.set(bad_json=True)
    with pytest.raises(service.FetchFailed, match='not JSON'):
        service.download('generic', 'https://x')
    answer.error(net.OutboundBlocked('private address'))
    with pytest.raises(service.FetchFailed) as blocked:
        service.download('generic', 'https://x')
    assert blocked.value.blocked is True
    answer.error(ConnectionError('boom'))
    with pytest.raises(service.FetchFailed) as failed:
        service.download('generic', 'https://x')
    assert failed.value.blocked is False and 'ConnectionError' in str(failed.value)


# --- fetching and the cache -------------------------------------------------------------------------

def test_a_fetch_keeps_the_answer_and_a_later_failure_keeps_the_last_good_one(flask_app, db_session, answer):
    source = add_source(db_session)
    answer.set({'temp': 21})
    service.fetch_source(flask_app.app, flask_app.db, flask_app.socketio, source.id)
    db_session.expire_all()
    assert service.read_cache(db_session_db(flask_app), source.id) == {'temp': 21}
    assert db_session.get(ApiSource, source.id).is_valid is True

    answer.error(ConnectionError('down'))
    service.fetch_source(flask_app.app, flask_app.db, flask_app.socketio, source.id)
    db_session.expire_all()
    fresh = db_session.get(ApiSource, source.id)
    assert fresh.last_failure is not None and 'ConnectionError' in fresh.last_error
    assert service.read_cache(db_session_db(flask_app), source.id) == {'temp': 21}       # still the last good answer


def db_session_db(flask_app):
    return flask_app.db


def test_reading_a_source_that_has_nothing_is_none(flask_app, db_session):
    assert service.read_cache(flask_app.db, 'nonsense') is None
    assert service.read_cache(flask_app.db, 999999) is None
    source = add_source(db_session)
    assert service.read_cache(flask_app.db, source.id) is None


def test_only_sources_that_are_due_are_fetched(flask_app, db_session):
    now = utcnow_naive()
    never = add_source(db_session, polling_enabled=True, polling_interval=300)
    fresh = add_source(db_session, polling_enabled=True, polling_interval=300, last_success=now)
    old = add_source(db_session, polling_enabled=True, polling_interval=300, last_success=now - timedelta(seconds=400))
    off = add_source(db_session, polling_enabled=False)
    due = service.due_sources(flask_app.db)
    assert never.id in due and old.id in due and fresh.id not in due and off.id not in due


# --- content that shows a source --------------------------------------------------------------------

def test_content_is_rendered_again_when_its_source_has_new_data(flask_app, db_session, pretalx_on, make_contenttype_with_field):
    source = add_source(db_session, adapter='pretalx')
    other = add_source(db_session, adapter='pretalx')
    mine = make_contenttype_with_field('pretalx_table', str(source.id))
    theirs = make_contenttype_with_field('pretalx_table', str(other.id))
    assert service.elements_using(flask_app.db, source.id) == [mine]
    assert sorted(service.elements_using(flask_app.db)) == sorted([mine, theirs])
    assert service.elements_using(flask_app.db, 424242) == []


def test_new_data_renders_the_content_of_that_source_again_and_tells_the_screens(flask_app, db_session, pretalx_on, answer,
                                                                             make_contenttype_with_field, monkeypatch):
    from application.models import ContentElement
    source = add_source(db_session, adapter='pretalx')
    element_id = make_contenttype_with_field('pretalx_table', str(source.id))
    sent = []
    monkeypatch.setattr('application.socketio_handlers.upd_content.send_upd_content',
                        lambda sio, db, content_ids=None: sent.append(list(content_ids)))
    answer.set({'schedule': {'conference': {'days': []}}})
    service.fetch_source(flask_app.app, flask_app.db, flask_app.socketio, source.id)
    db_session.expire_all()
    assert db_session.get(ContentElement, element_id).html != 'STALE'
    assert sent == [[element_id]]


# --- admin handlers ---------------------------------------------------------------------------------

def _client(flask_app, user):
    client = flask_app.socketio.test_client(flask_app.app, auth={'token': create_token(flask_app.app, user)})
    assert client.is_connected()
    client.get_received()
    return client


@pytest.fixture()
def superadmin(flask_app, db_session, make_user, make_group):
    from application.models import UserGroup
    user = make_user()
    group = make_group(is_superadmin=True)
    db_session.add(UserGroup(user_id=user.id, group_id=group.id))
    db_session.commit()
    client = _client(flask_app, user)
    yield client
    client.disconnect()


def call(client, name, data=None):
    return client.emit(f'displayhive:admin:apisources:cts:{name}', data or {}, callback=True)


def test_adding_a_source_checks_the_address_once_and_keeps_the_answer(superadmin, db_session, answer):
    answer.set({'a': 1})
    result = call(superadmin, 'add_source', {'name': 'Weather', 'url': 'https://api.example/w', 'adapter': 'generic'})
    assert result['success'] and result['is_valid'] is True
    source = db_session.get(ApiSource, result['id'])
    assert source.adapter == 'generic' and json.loads(source.cache.cached_json) == {'a': 1}
    assert source.polling_enabled is False


def test_a_source_that_does_not_answer_is_still_saved_but_marked_invalid(superadmin, db_session, answer):
    answer.error(ConnectionError('nothing'))
    result = call(superadmin, 'add_source', {'name': 'Late', 'url': 'https://api.example/l', 'adapter': 'generic'})
    assert result['success'] and result['is_valid'] is False and result['error']
    assert db_session.get(ApiSource, result['id']).is_valid is False


def test_a_blocked_address_is_not_saved_and_unknown_adapters_are_refused(superadmin, db_session, answer):
    answer.error(net.OutboundBlocked('private address'))
    result = call(superadmin, 'add_source', {'name': 'In', 'url': 'http://127.0.0.1/x', 'adapter': 'generic'})
    assert result['success'] is False and db_session.query(ApiSource).count() == 0
    refused = call(superadmin, 'add_source', {'name': 'X', 'url': 'https://x', 'adapter': 'nope'})
    assert refused['success'] is False and 'Unknown' in refused['error']
    assert call(superadmin, 'add_source', {'name': '', 'url': ''})['success'] is False


def test_update_and_delete(superadmin, db_session):
    source = add_source(db_session)
    assert call(superadmin, 'update_source', {'id': source.id, 'name': 'New', 'polling_enabled': True, 'polling_interval': 5})['success']
    db_session.expire_all()
    fresh = db_session.get(ApiSource, source.id)
    assert (fresh.name, fresh.polling_enabled, fresh.polling_interval) == ('New', True, service.MIN_INTERVAL)
    assert call(superadmin, 'update_source', {'id': source.id, 'polling_interval': 'soon'})['success'] is False
    assert call(superadmin, 'delete_source', {'id': source.id})['success']
    assert db_session.get(ApiSource, source.id) is None


def test_the_cache_can_be_read_and_the_list_names_the_adapters(superadmin, db_session):
    source = add_source(db_session)
    assert call(superadmin, 'get_cache', {'id': source.id})['success'] is False
    db_session.add(ApiCache(source_id=source.id, cached_json='{"x": 1}', fetched_at=utcnow_naive()))
    db_session.commit()
    assert call(superadmin, 'get_cache', {'id': source.id})['data'] == {'x': 1}
    listed = call(superadmin, 'get_sources')
    assert listed['sources'][0]['has_cache'] is True and listed['adapters'][0]['id'] == 'generic'


def test_pushing_the_list_reaches_the_admins(superadmin, flask_app, db_session):
    add_source(db_session)
    superadmin.get_received()
    service.push_sources(flask_app.app, flask_app.db, flask_app.socketio)
    names = [m['name'] for m in superadmin.get_received()]
    assert service.EVENT_SOURCES in names


# --- the core migration -----------------------------------------------------------------------------

def test_the_migration_moves_the_pretalx_tables_and_the_rights_to_the_new_names(tmp_path):
    import importlib.util
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    path = 'migrations/versions/b7e3a1c5d9f2_api_sources.py'
    spec = importlib.util.spec_from_file_location('api_sources_migration', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    engine = sa.create_engine(f'sqlite:///{tmp_path / "old.db"}')
    with engine.begin() as conn:
        for statement in (
            'CREATE TABLE pretalx_api_url (id INTEGER PRIMARY KEY, name VARCHAR(255) NOT NULL, url TEXT NOT NULL, '
            'polling_enabled BOOLEAN NOT NULL DEFAULT 0, polling_interval INTEGER NOT NULL DEFAULT 300, '
            'last_success DATETIME, last_failure DATETIME, is_valid BOOLEAN)',
            'CREATE TABLE pretalx_api_cache (id INTEGER PRIMARY KEY, api_url_id INTEGER NOT NULL '
            'REFERENCES pretalx_api_url(id), cached_json TEXT NOT NULL, fetched_at DATETIME NOT NULL)',
            'CREATE TABLE right_definition (id INTEGER PRIMARY KEY, key VARCHAR(100), category VARCHAR(50), label VARCHAR(200))',
            'CREATE TABLE group_right (group_id INTEGER, right_id INTEGER)',
            'CREATE TABLE user_right (user_id INTEGER, right_id INTEGER, value BOOLEAN)',
            "INSERT INTO pretalx_api_url (id, name, url) VALUES (3, 'Main', 'https://x')",
            "INSERT INTO pretalx_api_cache (id, api_url_id, cached_json, fetched_at) VALUES (1, 3, '{}', '2026-01-01')",
            "INSERT INTO right_definition (id, key, category, label) VALUES (1, 'displayhive.pretalx.page', 'pretalx', 'p'), "
            "(2, 'displayhive.pretalx.manage', 'pretalx', 'm')",
            'INSERT INTO group_right (group_id, right_id) VALUES (10, 1), (11, 2)',
            'INSERT INTO user_right (user_id, right_id, value) VALUES (5, 2, 1)',
        ):
            conn.execute(sa.text(statement))
        with Operations.context(MigrationContext.configure(conn)):
            module.upgrade()
        tables = set(sa.inspect(conn).get_table_names())
        assert 'api_source' in tables and 'pretalx_api_url' not in tables and 'pretalx_api_cache' not in tables
        assert conn.execute(sa.text('SELECT id, name, adapter FROM api_source')).fetchall() == [(3, 'Main', 'pretalx')]
        assert conn.execute(sa.text('SELECT source_id FROM api_cache')).fetchall() == [(3,)]
        keys = dict(conn.execute(sa.text('SELECT key, id FROM right_definition')).fetchall())
        assert conn.execute(sa.text('SELECT group_id FROM group_right WHERE right_id = :r'),
                            {'r': keys['apisources.page']}).fetchall() == [(10,)]
        assert conn.execute(sa.text('SELECT user_id FROM user_right WHERE right_id = :r'),
                            {'r': keys['apisources.manage']}).fetchall() == [(5,)]
        assert conn.execute(sa.text('SELECT group_id FROM group_right WHERE right_id = 1')).fetchall() == [(10,)]   # the old stay
