"""Admin socket handlers for user-uploaded custom fonts.

Fonts are a small, shared design-asset library (like Gradients): upload via
POST /admin/api/fonts/upload (routes.py, multipart so a 10 MB font never hits
the Socket.IO message limit), and list/delete over Socket.IO. Upload/delete
require ``designs.edit``; listing is available to the pages that offer a
Font Family dropdown (Designs, Layouts/Container Design, Content Types).

The refreshed list is pushed to the admins as
``displayhive:admin:stc:upd_fonts`` ({data: [...]}) after every mutation, and
screens are sent a new content snapshot so their Design CSS picks up the
added/removed ``@font-face`` rules.
"""

import logging
import os

from flask import request

from application.socketio_handlers.actions import Fail, admin_action, get_or_fail, ok
from application.socketio_handlers.auth import fields
from application.utils.fonts import serialize_font

logger = logging.getLogger(__name__)

FONTS_PUSH_EVENT = 'displayhive:admin:stc:upd_fonts'


def _serialize_fonts(db) -> list:
    from application.models import Font

    fonts = db.session.execute(db.select(Font).order_by(Font.name, Font.id)).scalars().all()
    return [serialize_font(f) for f in fonts]


def emit_fonts(socketio, db, room=None) -> None:
    """Push the current font list to *room* (default: every connected admin)."""
    socketio.emit(FONTS_PUSH_EVENT, {'data': _serialize_fonts(db)}, room=room or 'admins')


def push_fonts_to_screens(socketio, app, db) -> None:
    """Send every screen a fresh content snapshot: @font-face rules are part of
    the generated Design CSS, so an uploaded or deleted font takes effect
    immediately (the screen updates itself; it does not need a full reload)."""
    try:
        from application.utils import push_content_list_to_all_screens
        push_content_list_to_all_screens(socketio, app, db)
    except Exception:
        logger.exception('Could not push the updated fonts to the screens')


def register_admin_font_handlers(socketio, app, db):
    from application.models import Font

    def fonts_folder():
        return app.config['FONTS_FOLDER']

    @socketio.on('displayhive:admin:cts:get_fonts')
    @admin_action('designs.page', 'layouts.page', 'contenttypes.page')
    def handle_get_fonts(data=None):
        emit_fonts(socketio, db, room=request.sid)
        return ok()

    @socketio.on('displayhive:admin:cts:delete_font')
    @admin_action('designs.edit')
    def handle_delete_font(data=None):
        (raw_id,) = fields(data, 'id')
        font = get_or_fail(db, Font, raw_id, 'Font')
        font_id, name, filename = font.id, font.name, font.filename
        db.session.delete(font)
        db.session.commit()

        folder = os.path.realpath(fonts_folder())
        target = os.path.realpath(os.path.join(folder, filename or ''))
        if filename and target.startswith(folder + os.sep) and os.path.isfile(target):
            try:
                os.remove(target)
            except OSError:
                logger.warning('Could not remove font file %s', target, exc_info=True)

        logger.info("font deleted id=%s name=%r", font_id, name)
        emit_fonts(socketio, db)
        push_fonts_to_screens(socketio, app, db)
        return ok()
