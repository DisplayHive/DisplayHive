import logging

from flask import request

logger = logging.getLogger(__name__)


def register_admin_designs_handlers(socketio, app, db):
    """Register socket handlers for the admin Designs page.

    A Design is a single global skin (html/css); exactly one is marked
    active/default at a time (flipped via the Settings page, see
    application/admin/settings/sockethandlers.py). Containers/layout are
    a separate concern — see application/admin/layouts.
    """
    from application.admin.designs.helper import (
        build_design_payload, emit_designs_update, upsert_container_styles,
        clean_indicator_color, clean_indicator_height, clean_indicator_direction,
        clean_transition, clean_transition_direction, clean_transition_duration, clean_transition_scope, clean_transition_stagger, clean_style_pair, TRANSITION_DEFAULT_DURATION_MS,
    )
    from application.socketio_handlers.actions import admin_action, get_or_fail, Fail, ok
    from application.models import Design, DesignContainerStyle, DesignGlobalStyle, Gradient

    def _ratios_json(raw):
        """Validated JSON list of the extra aspect ratios (base 16:9 excluded),
        or None when there are none."""
        import json
        from application.utils.aspect_ratio import parse_ratio_list
        ratios = parse_ratio_list(raw)
        return json.dumps(ratios) if ratios else None

    def _emit_designs(room=None):
        """Broadcast the current designs list."""
        emit_designs_update(socketio, app, db, room=room)

    def _push_screens_if_active(design):
        """Show a change of the Design on the screens — only if it is the one currently shown. The screens are sent
        the new content snapshot (it carries the Design) and update themselves; they are not reloaded."""
        if not design.isDefault:
            return
        from application.utils import push_content_list_to_all_screens
        push_content_list_to_all_screens(socketio, app, db)

    @socketio.on('displayhive:admin:cts:get_designs')
    @admin_action('designs.page')
    def get_admin_designs(message=None):
        """Emit the current designs list to the requesting client."""
        _emit_designs(room=request.sid)

    @socketio.on('displayhive:admin:cts:get_design')
    @admin_action('designs.page')
    def get_design(message=None):
        """Emit full design detail (including html and css) for a single design id."""
        if not message or not isinstance(message, dict):
            return
        design_id = message.get('id') or message.get('design_id')
        if not design_id:
            return
        design = db.session.get(Design, int(design_id))
        if not design:
            return
        payload = {
            'design': {
                'id': design.id,
                'name': design.name,
                'description': design.description or '',
                'html': design.html or '',
                'css': design.css or '',
                'background_color': design.background_color or '',
                'background_image_url': design.background_image_url or '',
                'background_repeat': design.background_repeat or '',
                'background_size': design.background_size or '',
                'background_opacity': design.background_opacity if design.background_opacity is not None else 100,
                'background_effect': design.background_effect or '',
                'background_effect_settings': design.background_effect_settings or '',
                'default_colors': design.default_colors or '',
                'aspect_ratios': design.aspect_ratios or '',
                'indicator_enabled': bool(design.indicator_enabled),
                'indicator_color': design.indicator_color or '',
                'indicator_height': design.indicator_height,
                'indicator_direction': design.indicator_direction or 'ltr',
                'transition': design.transition or '',
                'transition_direction': design.transition_direction or 'left',
                'transition_duration_ms': design.transition_duration_ms or TRANSITION_DEFAULT_DURATION_MS,
                'transition_sequential': bool(design.transition_sequential),
                'transition_unchanged': bool(design.transition_unchanged),
                'transition_scope': design.transition_scope or 'container',
                'transition_stagger': design.transition_stagger or 'none',
                'is_default': bool(getattr(design, 'isDefault', False)),
            }
        }
        socketio.emit('displayhive:admin:stc:design_detail', payload, room=request.sid)

    @socketio.on('displayhive:admin:cts:create_design')
    @admin_action('designs.create')
    def handle_create_design(data=None):
        """Create a design from socket payload."""
        if not data or not isinstance(data, dict):
            raise Fail('Invalid payload')

        design = Design(
            name=data.get('name', ''),
            description=data.get('description', ''),
            html=data.get('html', ''),
            css=data.get('css', ''),
            background_color=data.get('background_color') or None,
            background_image_url=data.get('background_image_url') or None,
            background_repeat=data.get('background_repeat') or None,
            background_size=data.get('background_size') or None,
            background_opacity=data.get('background_opacity'),
            background_effect=data.get('background_effect') or None,
            background_effect_settings=data.get('background_effect_settings') or None,
            default_colors=data.get('default_colors') or None,
            aspect_ratios=_ratios_json(data.get('aspect_ratios')),
            indicator_enabled=bool(data.get('indicator_enabled')),
            indicator_color=clean_indicator_color(data.get('indicator_color')),
            indicator_height=clean_indicator_height(data.get('indicator_height')),
            indicator_direction=clean_indicator_direction(data.get('indicator_direction')),
            transition=clean_transition(data.get('transition')),
            transition_direction=clean_transition_direction(data.get('transition_direction')),
            transition_duration_ms=clean_transition_duration(data.get('transition_duration_ms')),
            transition_sequential=bool(data.get('transition_sequential')),
            transition_unchanged=bool(data.get('transition_unchanged')),
            transition_scope=clean_transition_scope(data.get('transition_scope')),
            transition_stagger=clean_transition_stagger(data.get('transition_stagger')),
        )
        db.session.add(design)
        db.session.flush()  # assigns design.id, needed for the global style row below

        # A brand-new Design has no CSS/global styles at all yet, so its
        # `.dh-container` text would render at the browser's default color —
        # black — which is unreadable against most backdrops. Seed a bright,
        # clearly-visible default (not white, so it still reads as "styled"
        # rather than a placeholder) that the Global Styles panel lets the
        # admin override immediately.
        db.session.add(DesignGlobalStyle(design_id=design.id, property='color', value='#ffff00'))
        db.session.commit()
        _emit_designs()
        return ok(id=design.id)

    def _store_global_styles(design_id, styles):
        """Make the stored global styles of a design exactly *styles* (a blank value removes the property)."""
        existing = {
            row.property: row
            for row in db.session.execute(
                db.select(DesignGlobalStyle).where(DesignGlobalStyle.design_id == design_id)
            ).scalars().all()
        }
        for prop, value in styles.items():
            value = (value or '').strip() if isinstance(value, str) or value is None else ''
            row = existing.get(prop)
            if not value or not clean_style_pair(prop, value):
                if row:
                    db.session.delete(row)
                continue
            if row:
                row.value = value
                db.session.add(row)
            else:
                db.session.add(DesignGlobalStyle(design_id=design_id, property=prop, value=value))

    def _store_gradients(design_id, gradient_ids):
        """Make the applied gradients of a design exactly *gradient_ids*, in this order (first = frontmost)."""
        from application.models import DesignGradient
        db.session.execute(db.delete(DesignGradient).where(DesignGradient.design_id == design_id))
        for order, gradient_id in enumerate(gradient_ids):
            db.session.add(DesignGradient(design_id=design_id, gradient_id=int(gradient_id), order=order))

    def _apply_design_fields(design, data):
        """Set the fields present in *data* on *design* (the update handler's rules, also used by the live preview)."""
        design.name = data.get('name', design.name)
        design.description = data.get('description', design.description)
        design.html = data.get('html', design.html)
        design.css = data.get('css', design.css)
        if 'background_color' in data:
            design.background_color = data.get('background_color') or None
        if 'background_image_url' in data:
            design.background_image_url = data.get('background_image_url') or None
        if 'background_repeat' in data:
            design.background_repeat = data.get('background_repeat') or None
        if 'background_size' in data:
            design.background_size = data.get('background_size') or None
        if 'background_opacity' in data:
            design.background_opacity = data.get('background_opacity')
        if 'background_effect' in data:
            design.background_effect = data.get('background_effect') or None
        if 'background_effect_settings' in data:
            design.background_effect_settings = data.get('background_effect_settings') or None
        if 'default_colors' in data:
            design.default_colors = data.get('default_colors') or None
        if 'aspect_ratios' in data:
            design.aspect_ratios = _ratios_json(data.get('aspect_ratios'))
        if 'indicator_enabled' in data:
            design.indicator_enabled = bool(data.get('indicator_enabled'))
        if 'indicator_color' in data:
            design.indicator_color = clean_indicator_color(data.get('indicator_color'))
        if 'indicator_height' in data:
            design.indicator_height = clean_indicator_height(data.get('indicator_height'))
        if 'indicator_direction' in data:
            design.indicator_direction = clean_indicator_direction(data.get('indicator_direction'))
        if 'transition' in data:
            design.transition = clean_transition(data.get('transition'))
        if 'transition_direction' in data:
            design.transition_direction = clean_transition_direction(data.get('transition_direction'))
        if 'transition_duration_ms' in data:
            design.transition_duration_ms = clean_transition_duration(data.get('transition_duration_ms'))
        if 'transition_sequential' in data:
            design.transition_sequential = bool(data.get('transition_sequential'))
        if 'transition_unchanged' in data:
            design.transition_unchanged = bool(data.get('transition_unchanged'))
        if 'transition_scope' in data:
            design.transition_scope = clean_transition_scope(data.get('transition_scope'))
        if 'transition_stagger' in data:
            design.transition_stagger = clean_transition_stagger(data.get('transition_stagger'))

    @socketio.on('displayhive:admin:cts:update_design')
    @admin_action('designs.edit')
    def handle_update_design(data=None):
        """Update a design from socket payload."""
        if not data or not isinstance(data, dict):
            raise Fail('Invalid payload')
        design = get_or_fail(db, Design, data.get('id'), 'Design')

        _apply_design_fields(design, data)
        # What the dialog's Global Styles and Gradients panels hold is saved together with the rest — they do not
        # touch the live system before. Absent (or null): not loaded in the dialog, so the stored ones stay.
        if isinstance(data.get('global_styles'), dict):
            _store_global_styles(design.id, data['global_styles'])
        if isinstance(data.get('gradient_ids'), list):
            _store_gradients(design.id, data['gradient_ids'])

        db.session.add(design)
        db.session.commit()
        _emit_designs()

        if design.isDefault:
            from application.admin.content import rerender
            rerender.schedule('design')          # content whose rendering uses the Design's palette
            _push_screens_if_active(design)
        return ok()

    @socketio.on('displayhive:admin:cts:preview_design')
    @admin_action('designs.edit', 'designs.create')
    def handle_preview_design(data=None):
        """What the screens would get for the Design in the dialog *as it is being edited*, saved or not.

        data: the dialog's fields (see update_design) and the ``id`` when the design is already stored. The
        stored rows it does not carry (global and container styles, gradients) are the saved ones. Nothing is
        written: the values are applied to the loaded design and rolled back.
        """
        data = data if isinstance(data, dict) else {}
        try:
            if data.get('id'):
                design = get_or_fail(db, Design, data.get('id'), 'Design')
            else:
                design = Design(name='', description='', html='', css='')
            _apply_design_fields(design, data)
            containers = _sample_containers(data) if data.get('sample_content_id') else None
            return ok(
                design=build_design_payload(
                    db, design,
                    global_styles=data['global_styles'] if isinstance(data.get('global_styles'), dict) else None,
                    gradient_ids=data['gradient_ids'] if isinstance(data.get('gradient_ids'), list) else None,
                ),
                containers=containers,
            )
        finally:
            db.session.rollback()

    def _sample_containers(data):
        """The containers of one of the instance's content elements, for the preview behind the design
        (``sample_content_id``, in the ratio ``aspect_ratio``): what a screen of that ratio would show of it."""
        from application.admin.content.scene import build_scene_containers
        from application.admin.layouts.helper import resolve_layout_ratio
        from application.models import ContentElement
        from application.security.permissions import has_right
        from application.socketio_handlers.auth import current_admin_user
        from application.utils.aspect_ratio import BASE_RATIO, normalize_ratio
        if not has_right(db, current_admin_user(), 'content.page'):
            raise Fail('Permission denied')
        try:
            element = db.session.get(ContentElement, int(data.get('sample_content_id')))
        except (TypeError, ValueError):
            element = None
        if element is None or element.contenttype is None or element.contenttype.layout is None:
            raise Fail('That content has no layout to show')
        ratio = resolve_layout_ratio(element.contenttype.layout, normalize_ratio(data.get('aspect_ratio')) or BASE_RATIO)
        return build_scene_containers(element.contenttype, element.html or '', db=db, ratio=ratio)

    @socketio.on('displayhive:admin:cts:get_design_preview_samples')
    @admin_action('content.page')
    def handle_get_design_preview_samples(data=None):
        """The instance's content that the Design dialog's preview can show behind the design: those whose
        content type has a layout. Needs the right to see content, like the Content page itself."""
        from application.models import ContentElement, Contenttype
        rows = db.session.execute(
            db.select(ContentElement.id, ContentElement.title, ContentElement.active, Contenttype.name)
            .join(Contenttype, ContentElement.contenttype_id == Contenttype.id)
            .where(Contenttype.layout_id.is_not(None))
            .order_by(ContentElement.title)
            .limit(300)
        ).all()
        return ok(samples=[
            {'id': row[0], 'title': row[1], 'active': bool(row[2]), 'contenttype': row[3]} for row in rows
        ])

    @socketio.on('displayhive:admin:cts:delete_design')
    @admin_action('designs.delete')
    def handle_delete_design(data=None):
        """Delete a design by id (socket)."""
        if not data or not isinstance(data, dict):
            raise Fail('Invalid payload')
        design = get_or_fail(db, Design, data.get('id') or data.get('design_id'), 'Design')

        was_default = bool(design.isDefault)
        db.session.execute(db.delete(DesignContainerStyle).where(DesignContainerStyle.design_id == design.id))
        db.session.execute(db.delete(DesignGlobalStyle).where(DesignGlobalStyle.design_id == design.id))
        db.session.delete(design)
        db.session.commit()
        _emit_designs()

        if was_default:
            from application.utils import push_content_list_to_all_screens
            push_content_list_to_all_screens(socketio, app, db)
        return ok()

    # --- Per-container style overrides (scoped key/value store) ----------

    # --- Gradients (reusable library, applied as a Design's body background) ---

    GRADIENT_TYPES = ('linear', 'radial', 'conic')

    def _serialize_gradient(g):
        import json
        try:
            stops = json.loads(g.stops or '[]')
        except (ValueError, TypeError):
            stops = []
        return {
            'id': g.id, 'name': g.name, 'type': g.type, 'repeating': bool(g.repeating),
            'angle': g.angle, 'shape': g.shape or '', 'size': g.size or '',
            'position_x': g.position_x, 'position_y': g.position_y, 'stops': stops,
        }

    def _emit_gradients(room=None):
        gradients = db.session.execute(db.select(Gradient).order_by(Gradient.name)).scalars().all()
        socketio.emit(
            'displayhive:admin:stc:upd_gradients',
            {'data': [_serialize_gradient(g) for g in gradients]},
            room=room or 'admins',
        )

    def _apply_gradient_fields(gradient, data):
        gradient.name = data.get('name', gradient.name)
        if data.get('type') in GRADIENT_TYPES:
            gradient.type = data['type']
        if 'repeating' in data:
            gradient.repeating = bool(data['repeating'])
        if data.get('angle') is not None:
            gradient.angle = int(data['angle'])
        if 'shape' in data:
            gradient.shape = data.get('shape') or None
        if 'size' in data:
            gradient.size = data.get('size') or None
        if data.get('position_x') is not None:
            gradient.position_x = float(data['position_x'])
        if data.get('position_y') is not None:
            gradient.position_y = float(data['position_y'])
        if data.get('stops') is not None:
            import json
            gradient.stops = json.dumps(data['stops'])

    @socketio.on('displayhive:admin:cts:get_gradients')
    @admin_action('designs.page')
    def get_gradients(message=None):
        _emit_gradients(room=request.sid)

    @socketio.on('displayhive:admin:cts:create_gradient')
    @admin_action('designs.create')
    def handle_create_gradient(data=None):
        if not data or not isinstance(data, dict):
            raise Fail('Invalid payload')
        gradient = Gradient(name=data.get('name') or 'Gradient')
        _apply_gradient_fields(gradient, data)
        db.session.add(gradient)
        db.session.commit()
        _emit_gradients()
        return ok(id=gradient.id)

    @socketio.on('displayhive:admin:cts:update_gradient')
    @admin_action('designs.edit')
    def handle_update_gradient(data=None):
        if not data or not isinstance(data, dict):
            raise Fail('Invalid payload')
        gradient_id = data.get('id')
        if not gradient_id:
            raise Fail('Missing id')
        gradient = db.session.get(Gradient, int(gradient_id))
        if not gradient:
            raise Fail('Gradient not found')

        _apply_gradient_fields(gradient, data)
        db.session.add(gradient)
        db.session.commit()
        _emit_gradients()

        # Push to screens for every Design currently using this gradient,
        # if any of them happens to be the active one.
        from application.models import DesignGradient
        design_ids = db.session.execute(
            db.select(DesignGradient.design_id).where(DesignGradient.gradient_id == gradient.id).distinct()
        ).scalars().all()
        for design in db.session.execute(db.select(Design).where(Design.id.in_(design_ids))).scalars().all():
            _push_screens_if_active(design)
        return ok()

    @socketio.on('displayhive:admin:cts:delete_gradient')
    @admin_action('designs.delete')
    def handle_delete_gradient(data=None):
        from application.models import DesignGradient

        if not data or not isinstance(data, dict):
            raise Fail('Invalid payload')
        gradient_id = data.get('id')
        if not gradient_id:
            raise Fail('Missing id')
        gradient = db.session.get(Gradient, int(gradient_id))
        if not gradient:
            raise Fail('Gradient not found')

        used_by = db.session.execute(
            db.select(db.func.count()).select_from(DesignGradient).where(DesignGradient.gradient_id == gradient.id)
        ).scalar_one()
        if used_by:
            raise Fail(f'Gradient is used by {used_by} design(s)')

        db.session.delete(gradient)
        db.session.commit()
        _emit_gradients()
        return ok()

    @socketio.on('displayhive:admin:cts:get_design_gradients')
    @admin_action('designs.page')
    def get_design_gradients(message=None):
        """Emit the ordered list of Gradient ids applied to one Design."""
        from application.models import DesignGradient

        if not message or not isinstance(message, dict):
            return
        design_id = message.get('design_id') or message.get('id')
        if not design_id:
            return
        design_id = int(design_id)

        gradient_ids = db.session.execute(
            db.select(DesignGradient.gradient_id)
            .where(DesignGradient.design_id == design_id)
            .order_by(DesignGradient.order, DesignGradient.id)
        ).scalars().all()

        socketio.emit(
            'displayhive:admin:stc:design_gradients',
            {'design_id': design_id, 'gradient_ids': list(gradient_ids)},
            room=request.sid,
        )

    # --- Global style overrides (applies to every container) --------------

    @socketio.on('displayhive:admin:cts:get_design_global_styles')
    @admin_action('designs.page')
    def get_design_global_styles(message=None):
        """Emit this Design's stored global style overrides.

        Payload shape: {design_id, data: {property: value}}
        """
        if not message or not isinstance(message, dict):
            return
        design_id = message.get('design_id') or message.get('id')
        if not design_id:
            return
        design_id = int(design_id)

        rows = db.session.execute(
            db.select(DesignGlobalStyle).where(DesignGlobalStyle.design_id == design_id)
        ).scalars().all()

        data = {row.property: row.value or '' for row in rows}

        socketio.emit(
            'displayhive:admin:stc:design_global_styles',
            {'design_id': design_id, 'data': data},
            room=request.sid,
        )

