"""Import/export of custom fonts, including malicious ZIP handling:

* export bundles Font rows + matching files under fonts/ (and pulls a font
  into a selective export when a Design references it);
* import validates every font file (extension + magic bytes), skips invalid
  / missing / duplicate entries, stores accepted files under fresh unique
  server-generated names consistent with the row;
* rows skipped in a merge never overwrite an existing font's file;
* duplicate filenames/names can't create /fonts/<file> ambiguity or 500s;
* a reset import wipes the database, media and fonts folders.
"""

import io
import json
import os
import re
import zipfile
from datetime import datetime, timezone

import pytest

from application.admin.importexport import service
from application.admin.importexport.exporter import export_database
from application.admin.importexport.importer import import_database
from application.core.factory import create_app
from application.core.timeutil import utcnow_naive
from application.models import Font, db


def ttf_bytes(tag=b'\x00'):
    return b'\x00\x01\x00\x00' + b'\x00' * 8 + tag * 8


def woff2_bytes():
    return b'wOF2' + b'\x00' * 44 + b'data'


def _zip(files: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return buf.getvalue()


def _font_row(**overrides):
    row = {
        'id': 1, 'uuid': 'u-font-1', 'name': 'Brand Font',
        'filename': 'brand-font-abc123def456.ttf', 'original_filename': 'Brand.ttf',
        'format': 'truetype', 'file_size': 1234,
        'created_at': datetime(2026, 1, 2, tzinfo=timezone.utc).isoformat(),
    }
    row.update(overrides)
    return row


@pytest.fixture()
def isolated(tmp_path):
    """A factory-built app with its own SQLite DB and DATA_DIR for reset imports."""
    app, _ = create_app({
        'SQLALCHEMY_DATABASE_URI': f"sqlite:///{tmp_path / 'fonts.db'}",
        'SQLITE_IN_USE': True,
        'TESTING': True,
        'FONTS_FOLDER': str(tmp_path / 'fonts'),
    }, startup=False)
    with app.app_context():
        db.create_all()
    return app


def _import_zip(app, payload, files, *, mode='reset', selection=None, conflict_resolution='skip'):
    raw = _zip({'db.json': json.dumps(payload), **files})
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        result = import_database(
            app, db, payload, selection=selection, mode=mode,
            conflict_resolution=conflict_resolution,
            font_archive=zf, fonts_folder=app.config['FONTS_FOLDER'],
        )
    db.session.expire_all()   # import_database ran in its own app context/session
    return result


# --- export ---------------------------------------------------------------------


def test_export_bundles_selected_font_file_only(isolated):
    with isolated.app_context():
        fonts_folder = isolated.config['FONTS_FOLDER']
        os.makedirs(fonts_folder, exist_ok=True)
        with open(os.path.join(fonts_folder, 'brand-font-abc123def456.ttf'), 'wb') as handle:
            handle.write(ttf_bytes(b'brand'))
        with open(os.path.join(fonts_folder, 'unrelated-999999999999.ttf'), 'wb') as handle:
            handle.write(ttf_bytes(b'other'))
        font = Font(uuid='u-brand', name='Brand Font', filename='brand-font-abc123def456.ttf',
                    original_filename='Brand.ttf', format='truetype', file_size=13, created_at=utcnow_naive())
        other = Font(uuid='u-other', name='Other Font', filename='unrelated-999999999999.ttf',
                     original_filename='Other.ttf', format='truetype', file_size=13, created_at=utcnow_naive())
        db.session.add_all([font, other])
        db.session.commit()

        buf = service.build_export_zip(isolated, db, {'fonts': ['u-brand']},
                                       str(isolated.config['DATA_DIR'] + '/media'), fonts_folder)
        with zipfile.ZipFile(buf) as zf:
            names = set(zf.namelist())
            payload = json.loads(zf.read('db.json'))
            assert payload['export_version'] == 14
            assert [f['uuid'] for f in payload['fonts']] == ['u-brand']
            assert 'fonts/brand-font-abc123def456.ttf' in names
            assert 'fonts/unrelated-999999999999.ttf' not in names
            assert zf.read('fonts/brand-font-abc123def456.ttf') == ttf_bytes(b'brand')


def test_selective_export_pulls_in_a_font_a_design_references(isolated):
    from application.models import Design
    with isolated.app_context():
        font = Font(uuid='u-brand', name='Brand Font', filename='brand-font-abc123def456.ttf',
                    format='truetype', file_size=13, created_at=utcnow_naive())
        design = Design(name='Font Design', html='', css="body { font-family: 'Brand Font', sans-serif; }")
        db.session.add_all([font, design])
        db.session.commit()
        exported = export_database(isolated, db, {'designs': [design.uuid]})
        assert [f['uuid'] for f in exported['fonts']] == ['u-brand']


def test_font_roundtrip_restores_row_and_file_under_a_fresh_safe_name(isolated):
    with isolated.app_context():
        fonts_folder = isolated.config['FONTS_FOLDER']
        os.makedirs(fonts_folder, exist_ok=True)
        data = ttf_bytes(b'roundtrip')
        original_name = 'brand-font-abc123def456.ttf'
        with open(os.path.join(fonts_folder, original_name), 'wb') as handle:
            handle.write(data)
        font = Font(uuid='u-round', name='Round Font', filename=original_name,
                    original_filename='Round.ttf', format='truetype', file_size=len(data),
                    created_at=utcnow_naive())
        db.session.add(font)
        db.session.commit()

        buf = service.build_export_zip(isolated, db, None, str(isolated.config['DATA_DIR'] + '/media'), fonts_folder)
        with zipfile.ZipFile(buf) as zf:
            payload = json.loads(zf.read('db.json'))
            assert 'fonts/' + original_name in zf.namelist()

        # "Another instance": the font row and file are gone.
        db.session.delete(font)
        db.session.commit()
        os.remove(os.path.join(fonts_folder, original_name))

        with zipfile.ZipFile(buf) as zf:
            result = import_database(isolated, db, payload, mode='reset', font_archive=zf, fonts_folder=fonts_folder)
        db.session.expire_all()
        assert result['success'], result
        assert result['counts']['fonts'] == 1

        restored = db.session.execute(db.select(Font)).scalar_one()
        assert restored.uuid == 'u-round' and restored.name == 'Round Font'
        assert restored.filename != original_name
        assert re.match(r'^round-font-[0-9a-f]{12}\.ttf$', restored.filename)
        assert os.listdir(fonts_folder) == [restored.filename]
        assert open(os.path.join(fonts_folder, restored.filename), 'rb').read() == data

        # The restored row and file agree: /fonts/<filename> serves it.
        response = isolated.test_client().get(f'/fonts/{restored.filename}')
        assert response.status_code == 200 and response.data == data


# --- malicious / invalid archives -------------------------------------------------


def test_import_validates_files_and_skips_unsafe_or_invalid_rows(isolated):
    with isolated.app_context():
        fonts_folder = isolated.config['FONTS_FOLDER']
        valid = ttf_bytes(b'valid')
        valid_woff2 = woff2_bytes()
        payload = {
            'export_version': 14,
            'fonts': [
                _font_row(id=1, uuid='u-good', name='Good Font', filename='good-abc123def456.ttf'),
                # Path in the row: only the sanitized basename locates the archive member,
                # and the stored file gets a fresh generated name (never the path).
                _font_row(id=2, uuid='u-trav', name='Traversal Font', filename='../../escape.ttf'),
                # Disguised HTML under a .ttf name.
                _font_row(id=3, uuid='u-disguised', name='Disguised', filename='disguised-abc123def456.ttf'),
                # HTML extension.
                _font_row(id=4, uuid='u-html', name='Html Page', filename='page-abc123def456.html'),
                # Listed row whose file is not in the archive.
                _font_row(id=5, uuid='u-missing', name='Missing File', filename='missing-abc123def456.ttf'),
                # CSS-unsafe family name.
                _font_row(id=6, uuid='u-badname', name="Ev'il", filename='badname-abc123def456.ttf'),
                # Duplicate of the first accepted font's name (case-insensitive).
                _font_row(id=7, uuid='u-dupname', name='good font', filename='dup-abc123def456.ttf'),
                _font_row(id=8, uuid='u-woff2', name='Second Font', filename='second-abc123def456.woff2',
                          format='woff2', file_size=len(valid_woff2)),
            ],
        }
        files = {
            'fonts/good-abc123def456.ttf': valid,
            'fonts/escape.ttf': valid,
            'fonts/disguised-abc123def456.ttf': b'<html><script>alert(1)</script></html>',
            'fonts/page-abc123def456.html': b'<html>not a font</html>',
            'fonts/badname-abc123def456.ttf': valid,
            'fonts/dup-abc123def456.ttf': valid,
            'fonts/second-abc123def456.woff2': valid_woff2,
            # Arbitrary extra file in the archive must never be extracted.
            'fonts/extra-unreferenced.html': b'<script>alert(2)</script>',
        }
        result = _import_zip(isolated, payload, files, mode='reset')
        assert result['success'], result
        assert result['counts']['fonts'] == 3

        rows = db.session.execute(db.select(Font).order_by(Font.name)).scalars().all()
        assert sorted(f.name for f in rows) == ['Good Font', 'Second Font', 'Traversal Font']
        stored = {f.filename for f in rows}
        assert len(stored) == 3
        for name in stored:
            assert re.match(r'^[a-z0-9-]+-[0-9a-f]{12}\.(ttf|woff2)$', name), name
            assert 'escape' not in name and 'disguised' not in name
        assert set(os.listdir(fonts_folder)) == stored
        # Nothing escaped the fonts folder.
        assert not os.path.exists(str(isolated.config['DATA_DIR'] + '/escape.ttf'))
        assert not os.path.exists(str(isolated.config['DATA_DIR'] + '/fonts/../escape.ttf'))
        assert not any(n.endswith('.html') for n in os.listdir(fonts_folder))

        reasons = {s['name']: s['reason'] for s in result['skipped_fonts']}
        assert 'not a valid font' in reasons['Disguised'].lower()
        assert 'invalid or unsupported filename' in reasons['Html Page'].lower()
        assert 'missing from archive' in reasons['Missing File'].lower()
        assert 'unsupported characters' in reasons["Ev'il"].lower()
        assert 'already exists' in reasons['good font'].lower()
        # The row with a traversal filename was accepted under a fresh safe name (present in rows above).
        assert 'Traversal Font' not in reasons


def test_reset_import_can_replace_a_local_font_with_the_same_name(isolated):
    with isolated.app_context():
        fonts_folder = isolated.config['FONTS_FOLDER']
        os.makedirs(fonts_folder, exist_ok=True)
        with open(os.path.join(fonts_folder, 'local-brand-111111111111.ttf'), 'wb') as handle:
            handle.write(ttf_bytes(b'local'))
        db.session.add(Font(uuid='u-local', name='Brand Font', filename='local-brand-111111111111.ttf',
                            format='truetype', file_size=13, created_at=utcnow_naive()))
        db.session.commit()

        payload = {'export_version': 14, 'fonts': [_font_row()]}
        result = _import_zip(isolated, payload,
                             {'fonts/brand-font-abc123def456.ttf': ttf_bytes(b'imported')},
                             mode='reset')
        assert result['success'], result
        assert result['counts']['fonts'] == 1
        assert not result.get('skipped_fonts')
        row = db.session.execute(db.select(Font)).scalar_one()
        assert row.uuid == 'u-font-1' and row.name == 'Brand Font'
        assert row.filename != 'brand-font-abc123def456.ttf'
        assert open(os.path.join(fonts_folder, row.filename), 'rb').read() == ttf_bytes(b'imported')


def test_merge_skipped_font_never_overwrites_existing_file(isolated):
    with isolated.app_context():
        fonts_folder = isolated.config['FONTS_FOLDER']
        os.makedirs(fonts_folder, exist_ok=True)
        existing_name = 'local-font-abc123def456.ttf'
        original = ttf_bytes(b'original')
        with open(os.path.join(fonts_folder, existing_name), 'wb') as handle:
            handle.write(original)
        existing = Font(uuid='u-same', name='Local Font', filename=existing_name,
                        original_filename='Local.ttf', format='truetype', file_size=len(original),
                        created_at=utcnow_naive())
        db.session.add(existing)
        db.session.commit()
        existing_id = existing.id

        payload = {'export_version': 14, 'fonts': [_font_row(id=1, uuid='u-same', name='Local Font',
                                                              filename=existing_name)]}
        changed = ttf_bytes(b'changed')
        # Merge, conflict resolution "skip": the selected row is skipped and its file must not be written.
        result = _import_zip(isolated, payload, {'fonts/' + existing_name: changed}, mode='merge',
                             conflict_resolution='skip')
        assert result['success'] and result['counts']['fonts'] == 0
        row = db.session.get(Font, existing_id)
        assert row.filename == existing_name
        assert os.listdir(fonts_folder) == [existing_name]
        assert open(os.path.join(fonts_folder, existing_name), 'rb').read() == original

        # Overwrite, but the archive's "font" is disguised HTML: the row is skipped, existing stays intact.
        result = _import_zip(isolated, payload, {'fonts/' + existing_name: b'<html>evil</html>'},
                             mode='merge', conflict_resolution='overwrite')
        assert result['success'] and result['counts']['fonts'] == 0
        assert result['skipped_fonts'] and 'not a valid font' in result['skipped_fonts'][0]['reason'].lower()
        assert db.session.get(Font, existing_id).filename == existing_name
        assert os.listdir(fonts_folder) == [existing_name]
        assert open(os.path.join(fonts_folder, existing_name), 'rb').read() == original

        # Overwrite with a valid font: row updated to a fresh name, old file removed after commit.
        result = _import_zip(isolated, payload, {'fonts/' + existing_name: changed}, mode='merge',
                             conflict_resolution='overwrite')
        assert result['success'] and result['counts']['fonts'] == 1
        row = db.session.get(Font, existing_id)
        assert row.filename != existing_name and re.match(r'^local-font-[0-9a-f]{12}\.ttf$', row.filename)
        assert os.listdir(fonts_folder) == [row.filename]
        assert open(os.path.join(fonts_folder, row.filename), 'rb').read() == changed


def test_duplicate_filenames_are_renamed_so_both_serve_without_500(isolated):
    with isolated.app_context():
        valid = ttf_bytes(b'shared')
        payload = {
            'export_version': 14,
            'fonts': [
                _font_row(id=1, uuid='u-one', name='Font One', filename='shared-abc123def456.ttf'),
                _font_row(id=2, uuid='u-two', name='Font Two', filename='shared-abc123def456.ttf'),
            ],
        }
        result = _import_zip(isolated, payload, {'fonts/shared-abc123def456.ttf': valid}, mode='reset')
        assert result['success'], result
        assert result['counts']['fonts'] == 2
        rows = db.session.execute(db.select(Font)).scalars().all()
        names = {f.filename for f in rows}
        assert len(names) == 2 and 'shared-abc123def456.ttf' not in names
        client = isolated.test_client()
        for filename in names:
            response = client.get(f'/fonts/{filename}')
            assert response.status_code == 200 and response.data == valid


def test_duplicate_font_names_are_skipped_safely(isolated):
    with isolated.app_context():
        valid = ttf_bytes(b'dup')
        payload = {
            'export_version': 14,
            'fonts': [
                _font_row(id=1, uuid='u-one', name='Twin Font', filename='twin-one-abc123def456.ttf'),
                _font_row(id=2, uuid='u-two', name='twin font', filename='twin-two-abc123def456.ttf'),
            ],
        }
        files = {
            'fonts/twin-one-abc123def456.ttf': valid,
            'fonts/twin-two-abc123def456.ttf': ttf_bytes(b'dup2'),
        }
        result = _import_zip(isolated, payload, files, mode='reset')
        assert result['success'], result
        assert result['counts']['fonts'] == 1
        assert result['skipped_fonts'] and 'already exists' in result['skipped_fonts'][0]['reason']
        row = db.session.execute(db.select(Font)).scalar_one()
        assert row.name == 'Twin Font'
        assert os.listdir(isolated.config['FONTS_FOLDER']) == [row.filename]


def test_json_only_import_skips_font_rows_with_a_reason(isolated):
    with isolated.app_context():
        payload = {'export_version': 14, 'fonts': [_font_row()]}
        result = import_database(isolated, db, payload, mode='merge', font_archive=None,
                                 fonts_folder=isolated.config['FONTS_FOLDER'])
        db.session.expire_all()
        assert result['success'] and result['counts']['fonts'] == 0
        assert result['skipped_fonts'][0]['reason'] == 'font files are only included in ZIP exports'


def test_reset_import_wipes_uploaded_fonts_even_when_file_has_none(isolated, tmp_path, monkeypatch):
    with isolated.app_context():
        fonts_folder = isolated.config['FONTS_FOLDER']
        os.makedirs(fonts_folder, exist_ok=True)
        with open(os.path.join(fonts_folder, 'existing-abc123def456.ttf'), 'wb') as handle:
            handle.write(ttf_bytes())
        db.session.add(Font(uuid='u-existing', name='Existing', filename='existing-abc123def456.ttf',
                            format='truetype', file_size=13, created_at=utcnow_naive()))
        db.session.commit()

    # The workflow itself (not import_database alone) wipes media + fonts on reset.
    monkeypatch.setattr(service, '_finish_import', lambda result, **kwargs: result)
    stage_dir = tmp_path / 'stage'
    stage_dir.mkdir()
    payload = {'export_version': 14, 'fonts': []}
    token = service.stage_import(str(stage_dir), payload, _zip({'db.json': json.dumps(payload)}))
    with isolated.app_context():
        result = service.apply_staged_import(
            str(stage_dir), token, selection=None, mode='reset', conflict_resolution='skip',
            app=isolated, db=db, socketio=None,
            media_folder=str(tmp_path / 'media'), renditions_folder=str(tmp_path / 'rend'),
            fonts_folder=isolated.config['FONTS_FOLDER'],
        )
        db.session.expire_all()
        assert result['success'], result
        assert db.session.execute(db.select(Font)).scalars().all() == []
        assert os.listdir(isolated.config['FONTS_FOLDER']) == []
