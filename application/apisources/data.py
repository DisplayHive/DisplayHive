"""API sources in an export and an import.

The cached answers are not exported (they are fetched again). A row is recognised across instances by its address
(``uuid`` is derived from it), so importing the same address twice does not make two.

Content refers to a source by its number (``serialized_input`` holds ``7`` for the source with id 7). An import in
*reset* mode keeps the numbers, so that content works as before. A *merge* gives new sources new numbers: content
imported along with them still points at the old ones and has to be pointed at the new source once.
"""

import uuid as uuidlib

from application.models import ApiSource
from application.plugins.handlers import DataSection

SECTION_ID = 'apisources'
_NAMESPACE = uuidlib.UUID('0b6c1c64-6a56-5b3b-9a7e-5d7e1a4f6f10')    # the same as the Pretalx plugin used: old files match


def source_uuid(url: str) -> str:
    return str(uuidlib.uuid5(_NAMESPACE, (url or '').strip()))


def export_row(s: ApiSource) -> dict:
    return {'uuid': source_uuid(s.url), 'label': s.name, 'kind': 'source', 'id': s.id, 'name': s.name, 'adapter': s.adapter,
            'url': s.url, 'polling_enabled': bool(s.polling_enabled), 'polling_interval': s.polling_interval}


def import_source_rows(db, rows, mode, conflict_resolution, default_adapter='generic') -> int:
    """Write source rows (also the ``url`` rows of files from before sources were generic, which are Pretalx's)."""
    written = 0
    existing = {source_uuid(s.url): s for s in db.session.execute(db.select(ApiSource)).scalars().all()}
    for row in rows:
        url = (row.get('url') or '').strip()
        name = (row.get('name') or '').strip()
        if not url or not name:
            continue
        interval = max(30, int(row.get('polling_interval') or 300))
        found = existing.get(source_uuid(url))
        if found is not None:
            if mode != 'reset' and conflict_resolution != 'overwrite':
                continue
            found.name, found.polling_enabled, found.polling_interval = name, bool(row.get('polling_enabled')), interval
            written += 1
            continue
        new = ApiSource(name=name, url=url, adapter=row.get('adapter') or default_adapter,
                        polling_enabled=bool(row.get('polling_enabled')), polling_interval=interval)
        if mode == 'reset' and isinstance(row.get('id'), int):
            new.id = row['id']
        db.session.add(new)
        existing[source_uuid(url)] = new
        written += 1
    db.session.flush()
    _reset_sequence(db)
    return written


def _reset_sequence(db):
    if db.session.get_bind().dialect.name != 'postgresql':
        return
    db.session.execute(db.text(
        "SELECT setval(pg_get_serial_sequence('api_source', 'id'), COALESCE((SELECT MAX(id) FROM api_source), 1), "
        "(SELECT MAX(id) FROM api_source) IS NOT NULL)"))


class ApiSourcesData(DataSection):
    id = SECTION_ID
    label = 'API sources'

    def items(self, db):
        return [{'uuid': source_uuid(s.url), 'label': s.name}
                for s in db.session.execute(db.select(ApiSource).order_by(ApiSource.id)).scalars().all()]

    def existing_uuids(self, db):
        return {i['uuid'] for i in self.items(db)}

    def export_rows(self, db, uuids=None):
        return [export_row(s) for s in db.session.execute(db.select(ApiSource).order_by(ApiSource.id)).scalars().all()
                if uuids is None or source_uuid(s.url) in uuids]

    def clear(self, db):
        from application.models import ApiCache
        db.session.query(ApiCache).delete()
        db.session.query(ApiSource).delete()
        db.session.flush()

    def import_rows(self, db, rows, mode, conflict_resolution):
        return import_source_rows(db, rows, mode, conflict_resolution)
