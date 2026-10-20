"""Admin socket handlers for the API sources page.

    displayhive:admin:apisources:cts:get_sources   → {sources: [...], adapters: [...]}
    displayhive:admin:apisources:cts:add_source    {name, url, adapter}      (the address is fetched once to check it)
    displayhive:admin:apisources:cts:update_source {id, name?, polling_enabled?, polling_interval?}
    displayhive:admin:apisources:cts:delete_source {id}
    displayhive:admin:apisources:cts:fetch_source  {id}                      (fetch now)
    displayhive:admin:apisources:cts:get_cache     {id}                      → {data, fetched_at}

The list is pushed to every admin as ``displayhive:admin:apisources:stc:sources`` whenever it changes.
"""

import json

from application.apisources import service
from application.apisources.adapters import adapter_choices, get_adapter
from application.models import ApiCache, ApiSource
from application.socketio_handlers.actions import Fail, admin_action, get_or_fail, ok
from application.socketio_handlers.auth import fields

MAX_NAME = 255


def register_admin_apisources_handlers(socketio, app, db):
    def state() -> dict:
        rows = db.session.execute(db.select(ApiSource).order_by(ApiSource.id)).scalars().all()
        return {'sources': [service.source_to_dict(s) for s in rows], 'adapters': adapter_choices()}

    @socketio.on('displayhive:admin:apisources:cts:get_sources')
    @admin_action('apisources.page', 'apisources.manage')
    def get_sources(data=None):
        return ok(**state())

    @socketio.on('displayhive:admin:apisources:cts:add_source')
    @admin_action('apisources.manage')
    def add_source(data):
        name, url, adapter_id = fields(data, 'name', 'url', 'adapter')
        name, url, adapter_id = (str(name or '').strip(), str(url or '').strip(), str(adapter_id or 'generic').strip())
        if not name or not url:
            raise Fail('name and url are required')
        if len(name) > MAX_NAME:
            raise Fail('The name is too long')
        if adapter_id not in {a['id'] for a in adapter_choices()}:
            raise Fail('Unknown kind of API (is its plugin switched on?)')
        source = ApiSource(name=name, adapter=adapter_id, url=url, polling_enabled=False, polling_interval=300)
        db.session.add(source)
        db.session.flush()
        try:
            payload = service.download(adapter_id, url, timeout=10)
        except service.FetchFailed as problem:
            if problem.blocked:
                raise Fail(str(problem)) from None      # an address DisplayHive never fetches: not saved at all
            service.store_failure(source, str(problem))
            source.is_valid = False
            db.session.commit()
            service.push_sources(app, db, socketio)
            return ok(id=source.id, is_valid=False, error=str(problem))
        service.store_result(db, source, payload)
        db.session.commit()
        service.push_sources(app, db, socketio)
        return ok(id=source.id, is_valid=True)

    @socketio.on('displayhive:admin:apisources:cts:update_source')
    @admin_action('apisources.manage')
    def update_source(data):
        (source_id,) = fields(data, 'id')
        source = get_or_fail(db, ApiSource, source_id, 'API source')
        if data.get('name') is not None:
            source.name = str(data['name']).strip()[:MAX_NAME] or source.name
        if 'polling_enabled' in data:
            source.polling_enabled = bool(data['polling_enabled'])
        if 'polling_interval' in data:
            try:
                source.polling_interval = max(service.MIN_INTERVAL, int(data['polling_interval']))
            except (TypeError, ValueError):
                raise Fail('The interval must be a number of seconds') from None
        db.session.commit()
        service.push_sources(app, db, socketio)
        return ok()

    @socketio.on('displayhive:admin:apisources:cts:delete_source')
    @admin_action('apisources.manage')
    def delete_source(data):
        (source_id,) = fields(data, 'id')
        source = get_or_fail(db, ApiSource, source_id, 'API source')
        db.session.delete(source)
        db.session.commit()
        service.push_sources(app, db, socketio)
        return ok()

    @socketio.on('displayhive:admin:apisources:cts:fetch_source')
    @admin_action('apisources.manage')
    def fetch_source(data):
        (source_id,) = fields(data, 'id')
        source = get_or_fail(db, ApiSource, source_id, 'API source')
        socketio.start_background_task(service.fetch_source, app, db, socketio, source.id)
        return ok()

    @socketio.on('displayhive:admin:apisources:cts:get_cache')
    @admin_action('apisources.page', 'apisources.manage')
    def get_cache(data):
        (source_id,) = fields(data, 'id')
        source = get_or_fail(db, ApiSource, source_id, 'API source')
        cache = db.session.execute(db.select(ApiCache).where(ApiCache.source_id == source.id)).scalar_one_or_none()
        if cache is None:
            raise Fail('No cache available')
        return ok(data=json.loads(cache.cached_json), fetched_at=cache.fetched_at.isoformat())
