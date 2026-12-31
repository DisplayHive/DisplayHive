"""Uploaded custom fonts: validation/naming/CSS helpers, the upload route,
list/delete socket handlers, /fonts serving allowlist and Design CSS payloads."""

import io
import os
from types import SimpleNamespace

import pytest

from application.admin.fonts import storage
from application.core.timeutil import utcnow_naive
from application.security.auth import create_token
from tests.admin.test_admin_actions import superadmin_client  # noqa: F401  (fixture)
from application.utils.fonts import (
    FONT_FORMATS,
    MAX_FONT_SIZE,
    build_stored_font_filename,
    detect_font_format,
    font_face_css,
    font_faces_css,
    font_family_css,
    normalize_font_name,
    sanitize_imported_font_filename,
    validate_font_upload,
)


def ttf_bytes(tag=b'\x00'):
    """Minimal bytes with the SFNT TrueType magic and >= 12 bytes."""
    return b'\x00\x01\x00\x00' + b'\x00' * 8 + tag * 8


def otf_bytes():
    return b'OTTO' + b'\x00' * 8 + b'CFF ' * 8


def woff_bytes():
    return b'wOFF' + b'\x00' * 40 + b'data'


def woff2_bytes():
    return b'wOF2' + b'\x00' * 44 + b'data'


# --- magic-byte detection / validation ------------------------------------------


@pytest.mark.parametrize('data,expected', [
    (ttf_bytes(), 'truetype'),
    (b'true' + b'\x00' * 20, 'truetype'),
    (b'typ1' + b'\x00' * 20, 'truetype'),
    (otf_bytes(), 'opentype'),
    (woff_bytes(), 'woff'),
    (woff2_bytes(), 'woff2'),
    (b'<html><script>alert(1)</script></html>', None),
    (b'', None),
    (b'\x00\x01\x00', None),  # shorter than a sfnt header
    (b'wOFF' + b'\x00' * 10, None),  # shorter than a WOFF header
    (b'wOF2' + b'\x00' * 10, None),  # shorter than a WOFF2 header
])
def test_detect_font_format(data, expected):
    assert detect_font_format(data) == expected


@pytest.mark.parametrize('filename,data,expected', [
    ('Font.ttf', ttf_bytes(), 'truetype'),
    ('font.TTF', ttf_bytes(), 'truetype'),
    ('font.otf', otf_bytes(), 'opentype'),
    ('font.woff', woff_bytes(), 'woff'),
    ('font.woff2', woff2_bytes(), 'woff2'),
])
def test_validate_font_upload_accepts_matching_formats(filename, data, expected):
    fmt, error = validate_font_upload(filename, data)
    assert (fmt, error) == (expected, None)


@pytest.mark.parametrize('filename,data', [
    ('font.svg', b'<svg onload="alert(1)"></svg>'),
    ('font.eot', b'\x00\x00\x00\x00'),
    ('font', ttf_bytes()),
    ('font.ttf', b'<html><script>alert(1)</script></html>'),
    ('font.ttf', b''),
    ('font.woff', ttf_bytes()),   # extension doesn't match the bytes
    ('font.ttf', otf_bytes()),
    ('font.woff2', woff_bytes()),
])
def test_validate_font_upload_rejects_unsupported_or_disguised_files(filename, data):
    fmt, error = validate_font_upload(filename, data)
    assert fmt is None
    assert error


def test_validate_font_upload_size_limit():
    data = ttf_bytes()
    assert validate_font_upload('font.ttf', data, max_size=len(data)) == ('truetype', None)
    fmt, error = validate_font_upload('font.ttf', data, max_size=len(data) - 1)
    assert fmt is None
    assert 'too large' in error.lower()
    assert MAX_FONT_SIZE == 10 * 1024 * 1024


# --- font-family name handling --------------------------------------------------


@pytest.mark.parametrize('raw,expected', [
    ('My Brand Sans', 'My Brand Sans'),
    ('  Padded Name  ', 'Padded Name'),
    ('Noto Sans CJK (Bold)', 'Noto Sans CJK (Bold)'),
    ('C++ Mono', 'C++ Mono'),
    ('3D_Display.v2', '3D_Display.v2'),
    ('Café Ünicode', 'Café Ünicode'),
])
def test_normalize_font_name_accepts_safe_names(raw, expected):
    assert normalize_font_name(raw) == (expected, None)


@pytest.mark.parametrize('raw', [
    "Ev'il; } body { display: none",
    'quote"here',
    'back\\slash',
    'newline\nname',
    'semi;colon',
    'at@font-face',
    'slash/name',
])
def test_normalize_font_name_rejects_css_unsafe_characters(raw):
    name, error = normalize_font_name(raw)
    assert name is None
    assert error


def test_normalize_font_name_rejects_too_long_and_empty():
    name, error = normalize_font_name('A' * 101)
    assert name is None and 'too long' in error.lower()
    assert normalize_font_name('', fallback_filename=None)[0] is None


def test_normalize_font_name_derives_from_filename_when_blank():
    assert normalize_font_name('', fallback_filename='My_Brand Font!.ttf') == ('My_Brand Font', None)
    assert normalize_font_name('   ', fallback_filename='../weird.ttf') == ('weird', None)
    assert normalize_font_name('', fallback_filename='!!!.ttf') == ('Custom Font', None)


# --- stored / imported filenames ------------------------------------------------


@pytest.mark.parametrize('fmt,ext', [('truetype', '.ttf'), ('opentype', '.otf'), ('woff', '.woff'), ('woff2', '.woff2')])
def test_build_stored_font_filename_is_safe_and_unique(fmt, ext):
    a = build_stored_font_filename('My Brand Font!', fmt)
    b = build_stored_font_filename('My Brand Font!', fmt)
    assert a.endswith(ext)
    assert a.startswith('my-brand-font-')
    assert a != b
    assert '/' not in a and '..' not in a
    assert fmt in FONT_FORMATS


def test_build_stored_font_filename_avoids_taken_names():
    taken = set()
    first = build_stored_font_filename('My Font', 'woff2', taken)
    second = build_stored_font_filename('My Font', 'woff2', taken)
    assert first != second and {first, second} <= taken


def test_build_stored_font_filename_falls_back_for_non_ascii_names():
    name = build_stored_font_filename('字体', 'woff2')
    assert name.startswith('font-') and name.endswith('.woff2')


def test_sanitize_imported_font_filename_strips_paths_and_checks_extension():
    assert sanitize_imported_font_filename('myfont-abc123.ttf') == ('myfont-abc123.ttf', 'truetype')
    assert sanitize_imported_font_filename('../../myfont-abc123.woff2') == ('myfont-abc123.woff2', 'woff2')
    assert sanitize_imported_font_filename('sub/dir/a.otf') == ('a.otf', 'opentype')
    assert sanitize_imported_font_filename('evil.html') == (None, None)
    assert sanitize_imported_font_filename('..') == (None, None)
    assert sanitize_imported_font_filename('') == (None, None)
    assert sanitize_imported_font_filename("<script>.ttf") == (None, None)


# --- CSS generation --------------------------------------------------------------


def _font(**overrides):
    defaults = dict(name='My Font', filename='my-font-abc123.ttf', format='truetype')
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def test_font_family_css_quotes_name_with_fallback():
    assert font_family_css('My Font') == "'My Font', sans-serif"


def test_font_face_css_includes_rule_fields():
    css = font_face_css(_font())
    assert css.startswith('@font-face {')
    assert "font-family: 'My Font';" in css
    assert "src: url('/fonts/my-font-abc123.ttf') format('truetype');" in css
    assert 'font-display: swap;' in css


def test_font_face_css_escapes_malicious_stored_name_and_filename():
    css = font_face_css(_font(name="Ev'il\n{}", filename="a'b.ttf"))
    assert "font-family: 'Ev\\'il {}';" in css
    assert "url('/fonts/a\\'b.ttf')" in css
    assert '\n  font-family' in css  # the newline became a space inside the string


def test_font_faces_css_skips_rows_without_name_or_filename():
    css = font_faces_css([
        _font(), _font(name='', filename='x.ttf'), _font(name='X', filename=''),
        _font(name='B', filename='b.woff2', format='woff2'),
    ])
    assert css.count('@font-face') == 2
    assert "font-family: 'My Font';" in css
    assert "font-family: 'B';" in css and "format('woff2')" in css


# --- integration with the generated Design CSS payload -------------------------


def _add_font(db_session, name='Uploaded Sans', filename='uploaded-sans-deadbeef.woff2', fmt='woff2'):
    from application.models import Font
    font = Font(
        name=name, filename=filename, original_filename='UploadedSans.woff2',
        format=fmt, file_size=1234, created_at=utcnow_naive(),
    )
    db_session.add(font)
    db_session.flush()
    return font


def test_render_font_faces_css_and_build_design_payload(flask_app, db_session):
    from application.models import Design
    from application.admin.designs.helper import build_design_payload
    from application.utils.fonts import render_font_faces_css

    _add_font(db_session)
    design = Design(name='font-test-design', html='', css='body { color: #fff; }', isDefault=True)
    for existing in db_session.execute(flask_app.db.select(Design)).scalars():
        existing.isDefault = False
    db_session.add(design)
    db_session.flush()

    faces = render_font_faces_css(flask_app.db)
    assert "@font-face {" in faces
    assert "font-family: 'Uploaded Sans';" in faces
    assert "url('/fonts/uploaded-sans-deadbeef.woff2') format('woff2');" in faces
    assert 'font-display: swap;' in faces

    payload = build_design_payload(flask_app.db)
    assert payload['name'] == 'font-test-design'
    assert payload['css'].index('@font-face') < payload['css'].index('body { color: #fff; }')


def test_upd_content_payload_and_screen_page_include_font_faces(flask_app, db_session):
    from application.models import Design
    from application.socketio_handlers.upd_content import _build_payload

    _add_font(db_session, name='Screen Font', filename='screen-font-123456789abc.ttf', fmt='truetype')
    design = Design(name='font-screen-design', html='', css='body { color: #fff; }', isDefault=True)
    for existing in db_session.execute(flask_app.db.select(Design)).scalars():
        existing.isDefault = False
    db_session.add(design)
    db_session.flush()

    payload = _build_payload(flask_app.db, None)
    assert "@font-face {" in payload['design']['css']
    assert "font-family: 'Screen Font';" in payload['design']['css']
    assert "url('/fonts/screen-font-123456789abc.ttf') format('truetype');" in payload['design']['css']

    html = flask_app.app.test_client().get('/').get_data(as_text=True)
    assert 'Screen Font' in html
    assert '/fonts/screen-font-123456789abc.ttf' in html


# --- HTTP upload + serving allowlist --------------------------------------------


@pytest.fixture()
def uploader(flask_app, db_session, make_user):
    from application.models import Group, UserGroup
    user = make_user()
    group = db_session.query(Group).filter_by(is_superadmin=True).one()
    db_session.add(UserGroup(user_id=user.id, group_id=group.id))
    db_session.commit()
    return flask_app.app.test_client(), {'Authorization': f'Bearer {create_token(flask_app.app, user)}'}


@pytest.fixture()
def clean_fonts(flask_app):
    """Track newly created files/rows so each test leaves the shared DATA_DIR clean."""
    folder = flask_app.app.config['FONTS_FOLDER']
    before_files = set(os.listdir(folder)) if os.path.isdir(folder) else set()
    yield
    if os.path.isdir(folder):
        for name in set(os.listdir(folder)) - before_files:
            path = os.path.join(folder, name)
            if os.path.isfile(path):
                os.remove(path)


def _upload(client, headers, data=None, filename='brand.ttf', name='Brand Font'):
    payload = {'file': (io.BytesIO(data if data is not None else ttf_bytes()), filename)}
    if name is not None:
        payload['name'] = name
    return client.post('/admin/api/fonts/upload', data=payload, headers=headers, content_type='multipart/form-data')


def test_font_upload_stores_row_file_and_serves_it(flask_app, db_session, uploader, clean_fonts):
    from application.models import Font

    client, headers = uploader
    data = ttf_bytes(b'uploaded')
    response = _upload(client, headers, data=data, filename='../../MyBrand.ttf', name='Uploaded Brand')
    assert response.status_code == 200, response.get_json()
    body = response.get_json()
    assert body['success'] is True
    assert body['font']['name'] == 'Uploaded Brand'
    assert body['font']['css_value'] == "'Uploaded Brand', sans-serif"
    assert body['font']['original_filename'] == 'MyBrand.ttf'  # path stripped
    assert body['font']['url'].startswith('/fonts/') and body['font']['url'].endswith('.ttf')

    font = db_session.get(Font, body['id'])
    assert font is not None and font.name == 'Uploaded Brand' and font.format == 'truetype'
    assert '/' not in font.filename and '..' not in font.filename and font.original_filename == 'MyBrand.ttf'
    stored_path = os.path.join(flask_app.app.config['FONTS_FOLDER'], font.filename)
    assert open(stored_path, 'rb').read() == data

    client2 = flask_app.app.test_client()
    served = client2.get(f'/fonts/{font.filename}')
    assert served.status_code == 200
    assert served.data == data
    assert served.headers['Content-Type'].startswith('font/ttf')
    assert served.headers['Access-Control-Allow-Origin'] == '*'
    assert served.headers['Cross-Origin-Resource-Policy'] == 'cross-origin'
    assert 'immutable' in served.headers['Cache-Control']
    assert client2.get('/fonts/does-not-exist-1234.ttf').status_code == 404


def test_only_font_rows_are_served_from_the_fonts_folder(flask_app, db_session, clean_fonts):
    folder = flask_app.app.config['FONTS_FOLDER']
    os.makedirs(folder, exist_ok=True)
    orphan = 'orphan-html-not-in-db.html'
    with open(os.path.join(folder, orphan), 'w') as handle:
        handle.write('<script>alert(1)</script>')
    try:
        response = flask_app.app.test_client().get(f'/fonts/{orphan}')
        assert response.status_code == 404
        assert flask_app.app.test_client().get('/fonts/../fonts/' + orphan).status_code == 404
        assert flask_app.app.test_client().get('/fonts/../../etc/passwd').status_code == 404
    finally:
        os.remove(os.path.join(folder, orphan))


def test_upload_rejects_disguised_invalid_duplicate_and_too_large(flask_app, uploader, monkeypatch, clean_fonts):
    from application.admin.fonts import routes as font_routes
    from application.models import Font, db

    client, headers = uploader
    bad = _upload(client, headers, data=b'<html><script>alert(1)</script></html>', filename='fake.ttf', name='Fake')
    assert bad.status_code == 400 and 'not a valid font' in bad.get_json()['error']
    mismatch = _upload(client, headers, data=woff_bytes(), filename='fake.ttf', name='Mismatch')
    assert mismatch.status_code == 400 and 'does not match' in mismatch.get_json()['error']
    unsupported = _upload(client, headers, data=b'<svg/>', filename='font.svg', name='Svg')
    assert unsupported.status_code == 400 and 'Unsupported font file type' in unsupported.get_json()['error']

    first = _upload(client, headers, filename='orig.ttf', name='Unique Font')
    assert first.status_code == 200
    duplicate = _upload(client, headers, filename='orig2.ttf', name='unique font')
    assert duplicate.status_code == 400 and 'already exists' in duplicate.get_json()['error']
    assert len(db.session.execute(db.select(Font).where(Font.name == 'Unique Font')).scalars().all()) == 1

    monkeypatch.setattr(storage, 'MAX_FONT_SIZE', 100)
    monkeypatch.setattr(font_routes, 'MAX_FONT_SIZE', 100)
    too_large = _upload(client, headers, data=b'x' * 5000, filename='big.ttf', name='Big')
    assert too_large.status_code == 413


def test_upload_needs_login_and_designs_edit_right(flask_app, db_session, make_user, uploader):
    client = flask_app.app.test_client()
    assert _upload(client, {}).status_code == 401
    nobody = make_user()
    headers = {'Authorization': f'Bearer {create_token(flask_app.app, nobody)}'}
    assert _upload(client, headers).status_code == 401
    admin_client, admin_headers = uploader
    missing = admin_client.post('/admin/api/fonts/upload', data={'name': 'x'}, headers=admin_headers,
                                content_type='multipart/form-data')
    assert missing.status_code == 400
    assert missing.get_json()['error'] == 'No file provided'


def test_get_and_delete_font_handlers(flask_app, db_session, superadmin_client, clean_fonts):
    from application.models import Font
    font = Font(name='Socket Font', filename='socket-font-abcdef123456.woff2', format='woff2',
                file_size=10, created_at=utcnow_naive())
    db_session.add(font)
    db_session.commit()
    font_id = font.id
    folder = flask_app.app.config['FONTS_FOLDER']
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, 'socket-font-abcdef123456.woff2')
    with open(path, 'wb') as handle:
        handle.write(woff2_bytes())

    superadmin_client.get_received()
    ack = superadmin_client.emit('displayhive:admin:cts:get_fonts', {}, callback=True)
    assert ack == {'success': True}
    received = superadmin_client.get_received()
    pushes = [m for m in received if m['name'] == 'displayhive:admin:stc:upd_fonts']
    assert pushes and any(f['name'] == 'Socket Font' for f in pushes[-1]['args'][0]['data'])

    missing = superadmin_client.emit('displayhive:admin:cts:delete_font', {}, callback=True)
    assert missing == {'success': False, 'error': 'Missing id'}
    unknown = superadmin_client.emit('displayhive:admin:cts:delete_font', {'id': 10_000_000}, callback=True)
    assert unknown == {'success': False, 'error': 'Font not found'}

    deleted = superadmin_client.emit('displayhive:admin:cts:delete_font', {'id': font_id}, callback=True)
    assert deleted == {'success': True}
    assert db_session.get(Font, font_id) is None
    assert not os.path.exists(path)
