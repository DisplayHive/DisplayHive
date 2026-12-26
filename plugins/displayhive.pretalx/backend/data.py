"""What the Pretalx plugin puts into an export, and takes from an import: its display texts and times.

The API addresses are API sources of the core now (application/apisources/data.py). Files exported before that hold
them in this block as ``url`` rows; an import still reads those and makes them API sources of the Pretalx kind.
"""

import logging

from application.apisources.data import import_source_rows
from application.plugins.handlers import DataSection

from .models import load_models

logger = logging.getLogger(__name__)

SECTION_ID = 'displayhive.pretalx'
SETTINGS_UUID = 'settings'


class PretalxData(DataSection):
    id = SECTION_ID
    label = 'Conference schedule display texts'

    def items(self, db):
        m = load_models()
        if db.session.execute(db.select(m.PretalxSettings)).first() is not None:
            return [{'uuid': SETTINGS_UUID, 'label': 'Display texts and times'}]
        return []

    def existing_uuids(self, db):
        return {i['uuid'] for i in self.items(db)}

    def export_rows(self, db, uuids=None):
        m = load_models()
        out = []
        if uuids is None or SETTINGS_UUID in uuids:
            s = db.session.execute(db.select(m.PretalxSettings)).scalars().first()
            if s is not None:
                out.append({'uuid': SETTINGS_UUID, 'label': 'Display texts and times', 'kind': 'settings',
                            'time_format': s.time_format, 'end_of_day': s.end_of_day, 'no_session_text': s.no_session_text,
                            'coming_up_text': s.coming_up_text, 'invalid_data_text': s.invalid_data_text,
                            'sim_datetime': s.sim_datetime})
        return out

    def clear(self, db):
        db.session.query(load_models().PretalxSettings).delete()
        db.session.flush()

    def import_rows(self, db, rows, mode, conflict_resolution):
        m = load_models()
        written = 0
        legacy_urls = []
        for row in rows:
            if row.get('kind') != 'settings':
                legacy_urls.append(row)
                continue
            current = db.session.execute(db.select(m.PretalxSettings)).scalars().first()
            if current is not None and (mode != 'reset' and conflict_resolution != 'overwrite'):
                continue
            if current is None:
                current = m.PretalxSettings()
                db.session.add(current)
            for key in ('time_format', 'end_of_day', 'no_session_text', 'coming_up_text', 'invalid_data_text', 'sim_datetime'):
                if key in row:
                    setattr(current, key, row[key])
            written += 1
        written += import_source_rows(db, legacy_urls, mode, conflict_resolution, default_adapter='pretalx')
        db.session.flush()
        return written
