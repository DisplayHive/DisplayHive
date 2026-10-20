"""The Design dialog's live preview: the screens' payload for the design as edited, without saving it."""

import pytest

from application.models import Design, db
from application.security.auth import create_token

PREVIEW = 'displayhive:admin:cts:preview_design'


@pytest.fixture()
def superadmin_client(flask_app, db_session, make_user, make_group):
    from application.models import UserGroup
    user = make_user()
    db_session.add(UserGroup(user_id=user.id, group_id=make_group(is_superadmin=True).id))
    db_session.commit()
    client = flask_app.socketio.test_client(flask_app.app, auth={'token': create_token(flask_app.app, user)})
    client.get_received()
    yield client
    client.disconnect()


@pytest.fixture()
def rightless_client(flask_app, db_session, make_user):
    client = flask_app.socketio.test_client(flask_app.app, auth={'token': create_token(flask_app.app, make_user())})
    client.get_received()
    yield client
    client.disconnect()


@pytest.fixture()
def design(db_session):
    d = Design(name='stored', description='', html='<p>stored</p>', css='.a{color:red}', background_color='#112233',
               transition='fade')
    db_session.add(d)
    db_session.commit()
    return d


def test_the_preview_shows_unsaved_values_and_changes_nothing(superadmin_client, design, db_session):
    ack = superadmin_client.emit(PREVIEW, {
        'id': design.id, 'html': '<p>edited</p>', 'css': '.b{color:blue}', 'background_color': '#abcdef',
        'transition': 'slide', 'transition_direction': 'up', 'indicator_enabled': True,
    }, callback=True)
    payload = ack['design']
    assert ack['success'] is True
    assert payload['html'] == '<p>edited</p>'
    assert '.b{color:blue}' in payload['css'] and '#abcdef' in payload['css'] and '#112233' not in payload['css']
    assert payload['transition']['type'] == 'slide' and payload['transition']['direction'] == 'up'
    assert payload['indicator']['enabled'] is True
    db_session.expire_all()
    stored = db_session.get(Design, design.id)
    assert (stored.html, stored.css, stored.background_color, stored.transition) == ('<p>stored</p>', '.a{color:red}', '#112233', 'fade')


def test_a_design_that_is_not_stored_yet_can_be_previewed(superadmin_client, db_session):
    before = db_session.execute(db.select(db.func.count(Design.id))).scalar()
    ack = superadmin_client.emit(PREVIEW, {'html': '<h1>new</h1>', 'css': 'h1{color:green}'}, callback=True)
    assert ack['success'] is True and ack['design']['html'] == '<h1>new</h1>' and 'h1{color:green}' in ack['design']['css']
    assert db_session.execute(db.select(db.func.count(Design.id))).scalar() == before


def test_the_preview_needs_a_design_right(rightless_client, design):
    assert rightless_client.emit(PREVIEW, {'id': design.id}, callback=True) == {'success': False, 'error': 'Permission denied'}


def test_unknown_designs_and_bad_payloads_are_answered(superadmin_client):
    assert superadmin_client.emit(PREVIEW, {'id': 99999}, callback=True)['success'] is False
    assert superadmin_client.emit(PREVIEW, 'nonsense', callback=True)['success'] is True  # nothing to apply: a blank design


# --- the instance's own content behind the design ---------------------------------------------------------------


@pytest.fixture()
def sample_content(db_session):
    from application.models import ContentContainer, ContentElement, Contenttype, Layout, TagConfig
    container = ContentContainer(name='main', top=10, left=10, width=80, height=80, order=1)
    layout = Layout(name='sample-layout')
    db_session.add_all([container, layout])
    db_session.flush()
    layout.contentcontainers.append(container)
    contenttype = Contenttype(name='sample-type', layout=layout)
    db_session.add(contenttype)
    db_session.flush()
    db_session.add(TagConfig(contenttype_id=contenttype.id, field_name='headline', field_label='Headline', field_handler='textklein',
                             contentcontainer_id=container.id))
    element = ContentElement(title='Sample slide', active=True, duration=10, contenttype_id=contenttype.id,
                             serialized_input='{"headline": "Hello instance"}',
                             html='{"%d": "<p>Hello instance</p>"}' % container.id)
    db_session.add(element)
    db_session.commit()
    return element, container


def test_the_samples_list_offers_content_that_has_a_layout(superadmin_client, sample_content):
    element, _ = sample_content
    ack = superadmin_client.emit('displayhive:admin:cts:get_design_preview_samples', {}, callback=True)
    assert ack['success'] is True
    assert {'id': element.id, 'title': 'Sample slide', 'active': True, 'contenttype': 'sample-type'} in ack['samples']


def test_the_preview_can_show_a_content_element_behind_the_design(superadmin_client, design, sample_content):
    element, container = sample_content
    ack = superadmin_client.emit(PREVIEW, {'id': design.id, 'sample_content_id': element.id, 'aspect_ratio': '16:9'}, callback=True)
    assert ack['success'] is True
    assert ack['containers'][str(container.id)]['html'] == '<p>Hello instance</p>'
    assert ack['containers'][str(container.id)]['width'] == 80
    # without a sample no containers come back (the dialog then uses its own generic sample)
    assert superadmin_client.emit(PREVIEW, {'id': design.id}, callback=True)['containers'] is None


def test_instance_content_in_the_preview_needs_the_right_to_see_content(flask_app, db_session, make_user, make_group, sample_content):
    from application.models import UserGroup
    user = make_user(username='designer')
    group = make_group(name='designers')
    db_session.add(UserGroup(user_id=user.id, group_id=group.id))
    from application.models import GroupRight, RightDefinition
    right = db_session.execute(db.select(RightDefinition).where(RightDefinition.key == 'designs.edit')).scalar_one()
    db_session.add(GroupRight(group_id=group.id, right_id=right.id))
    db_session.commit()
    client = flask_app.socketio.test_client(flask_app.app, auth={'token': create_token(flask_app.app, user)})
    client.get_received()
    try:
        element, _ = sample_content
        assert client.emit(PREVIEW, {'html': '<p>x</p>'}, callback=True)['success'] is True           # the design itself: fine
        denied = client.emit(PREVIEW, {'html': '<p>x</p>', 'sample_content_id': element.id}, callback=True)
        assert denied == {'success': False, 'error': 'Permission denied'}
        assert client.emit('displayhive:admin:cts:get_design_preview_samples', {}, callback=True) == {
            'success': False, 'error': 'Permission denied'}
    finally:
        client.disconnect()


def test_a_content_element_without_layout_or_unknown_is_refused(superadmin_client, db_session):
    assert superadmin_client.emit(PREVIEW, {'sample_content_id': 99999}, callback=True)['success'] is False
    assert superadmin_client.emit(PREVIEW, {'sample_content_id': 'x'}, callback=True)['success'] is False


# --- what the panels hold is saved with the design, not before ------------------------------------------------------


def _gradient(db_session, name):
    from application.models import Gradient
    g = Gradient(name=name, type='linear', angle=90, repeating=False,
                 stops='[{"color": "#ff0000", "position": 0}, {"color": "#0000ff", "position": 100}]')
    db_session.add(g)
    db_session.commit()
    return g


def test_the_preview_uses_unsaved_global_styles_and_gradients_without_storing_them(superadmin_client, design, db_session):
    from application.models import DesignGlobalStyle, DesignGradient
    gradient = _gradient(db_session, 'unsaved')
    ack = superadmin_client.emit(PREVIEW, {
        'id': design.id, 'global_styles': {'color': '#ff00ff', 'font-size': '4vh', 'bad prop': 'x', 'width': 'a;}b{'},
        'gradient_ids': [gradient.id],
    }, callback=True)
    css = ack['design']['css']
    assert '.dh-container {' in css and 'color: #ff00ff;' in css and 'font-size: 4vh;' in css
    assert 'bad prop' not in css and 'a;}' not in css
    assert 'linear-gradient(90deg' in css
    db_session.expire_all()
    assert db_session.execute(db.select(DesignGlobalStyle)).scalars().all() == []
    assert db_session.execute(db.select(DesignGradient)).scalars().all() == []


def test_saving_stores_the_global_styles_and_gradients_that_the_dialog_sends(superadmin_client, design, db_session):
    from application.models import DesignGlobalStyle, DesignGradient
    a, b = _gradient(db_session, 'a'), _gradient(db_session, 'b')
    ack = superadmin_client.emit('displayhive:admin:cts:update_design', {
        'id': design.id, 'name': 'stored', 'global_styles': {'color': '#123456', 'font-size': ''}, 'gradient_ids': [b.id, a.id],
    }, callback=True)
    assert ack['success'] is True
    db_session.expire_all()
    styles = {r.property: r.value for r in db_session.execute(db.select(DesignGlobalStyle)).scalars()}
    assert styles == {'color': '#123456'}
    ordered = db_session.execute(db.select(DesignGradient).order_by(DesignGradient.order)).scalars().all()
    assert [g.gradient_id for g in ordered] == [b.id, a.id]


def test_a_save_without_them_leaves_the_stored_ones_alone(superadmin_client, design, db_session):
    """A dialog whose Global Styles panel has not loaded yet sends nothing for them: it must not wipe the stored ones."""
    from application.models import DesignGlobalStyle
    db_session.add(DesignGlobalStyle(design_id=design.id, property='color', value='#abcdef'))
    db_session.commit()
    assert superadmin_client.emit('displayhive:admin:cts:update_design', {'id': design.id, 'name': 'renamed'}, callback=True)['success']
    assert superadmin_client.emit('displayhive:admin:cts:update_design',
                                  {'id': design.id, 'global_styles': None, 'gradient_ids': None}, callback=True)['success']
    db_session.expire_all()
    assert [r.value for r in db_session.execute(db.select(DesignGlobalStyle)).scalars()] == ['#abcdef']


def _spy_on_screens(monkeypatch):
    calls = {'push': 0, 'reload': 0}
    monkeypatch.setattr('application.utils.push_content_list_to_all_screens',
                        lambda *a, **k: calls.__setitem__('push', calls['push'] + 1))
    monkeypatch.setattr('application.utils.reload_devices_on_all_screens',
                        lambda *a, **k: calls.__setitem__('reload', calls['reload'] + 1))
    return calls


def test_editing_in_the_dialog_never_reaches_the_screens(superadmin_client, design, db_session, monkeypatch):
    """Only Save does: the preview (and the editing before it) must not push anything to the screens."""
    calls = _spy_on_screens(monkeypatch)
    design.isDefault = True
    db_session.commit()
    superadmin_client.emit(PREVIEW, {'id': design.id, 'css': '.x{}', 'global_styles': {'color': '#fff'}}, callback=True)
    assert calls == {'push': 0, 'reload': 0}


def test_saving_the_active_design_updates_the_screens_instead_of_reloading_them(superadmin_client, design, db_session, monkeypatch):
    calls = _spy_on_screens(monkeypatch)
    assert superadmin_client.emit('displayhive:admin:cts:update_design', {'id': design.id, 'css': '.a{}'}, callback=True)['success']
    assert calls == {'push': 0, 'reload': 0}          # not the active design: the screens do not care
    design.isDefault = True
    db_session.commit()
    assert superadmin_client.emit('displayhive:admin:cts:update_design', {'id': design.id, 'css': '.b{}'}, callback=True)['success']
    assert calls == {'push': 1, 'reload': 0}          # they get the new snapshot, which carries the Design


# --- the screens are updated in place, not reloaded --------------------------------------------------------------------


def test_turning_a_screen_updates_it_in_place_and_does_not_reload_its_devices(flask_app, superadmin_client, db_session):
    from application.core.timeutil import utcnow_naive
    from application.models import Device, Screen
    screen = Screen(name='turn-me', active=True, rotation=0, lastseen=utcnow_naive())
    db_session.add(screen)
    db_session.commit()
    db_session.add(Device(devicekey='dk-turn', screen_id=screen.id, is_active=True))
    db_session.commit()
    sent = []
    original = flask_app.socketio.emit

    def spy(event, *args, **kwargs):
        sent.append((event, kwargs.get('room')))
        return original(event, *args, **kwargs)

    flask_app.socketio.emit = spy
    try:
        ack = superadmin_client.emit('displayhive:screens:cts:rename_screen', {
            'id': screen.id, 'old_name': 'turn-me', 'new_name': 'turn-me', 'screengroup_ids': [], 'rotation': 90,
        }, callback=True)
    finally:
        flask_app.socketio.emit = original
    assert ack['success'] is True
    assert ('command', 'device_dk-turn') not in sent                       # no RELOAD
    assert ('upd_deviceconfig', 'device_dk-turn') in sent                   # the new rotation reaches the device
    db_session.expire_all()
    assert db_session.get(Screen, screen.id).rotation == 90
