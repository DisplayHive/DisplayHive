"""API sources (the core's) and a plugin's data (the Pretalx display texts) in export and import: "if selected"."""

import pytest
from sqlalchemy import text

from application.admin.importexport import plugin_data
from application.admin.importexport.exporter import export_database, export_manifest
from application.admin.importexport.importer import import_database, import_manifest
from application.plugins import loader
from application.plugins.registry import registry

SOURCES = 'apisources'


@pytest.fixture()
def pretalx(flask_app, db_session):
    loader.set_enabled(flask_app.db, 'displayhive.pretalx', True, host_version='1.0.0')
    db_session.execute(text("DELETE FROM api_cache"))
    db_session.execute(text("DELETE FROM api_source"))
    db_session.execute(text("INSERT INTO api_source (id, name, adapter, url, polling_enabled, polling_interval) VALUES "
                            "(7, 'Main', 'pretalx', 'https://pretalx.example/api/events/a/', TRUE, 120)"))
    db_session.commit()
    yield
    loader.unload('displayhive.pretalx')


def sources(db_session):
    return db_session.execute(text('SELECT id, name, polling_enabled, polling_interval, adapter FROM api_source ORDER BY id')).fetchall()


def test_the_sources_are_a_node_of_the_tree_next_to_the_core_types(flask_app, pretalx):
    manifest = export_manifest(flask_app.app, flask_app.db)
    key = plugin_data.key_of(SOURCES)
    assert [i['label'] for i in manifest[key]][0] == 'Main'
    assert manifest['_labels'][key] == 'API sources'


def test_everything_exports_the_section_and_a_selection_only_what_is_ticked(flask_app, pretalx):
    key = plugin_data.key_of(SOURCES)
    everything = export_database(flask_app.app, flask_app.db)['plugin_data'][SOURCES]
    assert [r['name'] for r in everything['rows']] == ['Main'] and everything['rows'][0]['adapter'] == 'pretalx'
    assert export_database(flask_app.app, flask_app.db, {})['plugin_data'] == {}            # nothing ticked
    ticked = export_database(flask_app.app, flask_app.db, {key: [everything['rows'][0]['uuid']]})['plugin_data']
    assert len(ticked[SOURCES]['rows']) == 1


def test_a_reset_import_keeps_the_numbers_so_content_still_points_at_its_source(flask_app, db_session, pretalx):
    # (a whole-database reset wipes every table, which the shared test database cannot take; the section is what is tested)
    section = plugin_data.all_sections()[SOURCES][1]
    rows = section.export_rows(flask_app.db)
    section.clear(flask_app.db)
    assert sources(db_session) == []
    assert section.import_rows(flask_app.db, rows, 'reset', 'skip') >= 1
    assert sources(db_session) == [(7, 'Main', 1, 120, 'pretalx')]


def test_a_merge_import_does_not_make_the_same_address_twice(flask_app, db_session, pretalx):
    data = export_database(flask_app.app, flask_app.db)
    result = import_database(flask_app.app, flask_app.db, data, mode='merge', conflict_resolution='skip')
    assert result['success'], result
    assert len(sources(db_session)) == 1
    data['plugin_data'][SOURCES]['rows'][0]['name'] = 'Renamed'
    import_database(flask_app.app, flask_app.db, data, mode='merge', conflict_resolution='overwrite')
    assert sources(db_session)[0][1] == 'Renamed'


def test_a_file_from_before_sources_were_generic_brings_its_addresses_as_pretalx_sources(flask_app, db_session, pretalx):
    section = registry.sections()['displayhive.pretalx'][1]
    db_session.execute(text("DELETE FROM api_source"))
    db_session.commit()
    old_row = {'uuid': 'x', 'kind': 'url', 'id': 7, 'name': 'Old', 'url': 'https://pretalx.example/old/',
               'polling_enabled': False, 'polling_interval': 300}
    assert section.import_rows(flask_app.db, [old_row], 'merge', 'skip') == 1
    assert sources(db_session) == [(sources(db_session)[0][0], 'Old', 0, 300, 'pretalx')]


def test_the_import_tree_marks_what_exists_and_leaves_out_a_plugin_that_is_off(flask_app, db_session, pretalx):
    data = export_database(flask_app.app, flask_app.db)
    key = plugin_data.key_of(SOURCES)
    assert import_manifest(data, flask_app.app, flask_app.db)[key][0]['conflict'] is True
    # the sources are the core's: they stay when the Pretalx plugin is off, only the plugin's own block is left out
    registry.remove_plugin('displayhive.pretalx')
    assert key in import_manifest(data, flask_app.app, flask_app.db)
    result = import_database(flask_app.app, flask_app.db, data, mode='merge')
    assert result['success'] and result['skipped_plugin_data'] == ['displayhive.pretalx']
