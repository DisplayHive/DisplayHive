"""HTTP route for custom font uploads: multipart, streamed to disk.

    POST /admin/api/fonts/upload
    Authorization: Bearer <jwt> or session cookie   (needs designs.edit)
    multipart/form-data: file, name?
    → {success, id, font} | {success: false, error}

Uploads go over HTTP rather than Socket.IO for the same reason as media
uploads: the Socket.IO message limit is 10 MB, while a base64-encoded 10 MB
font would be ~13.3 MB. The file is streamed into DATA_DIR's staging directory
by DataDirRequest (application/admin/media/routes.py, installed in
application/core/factory.py) and validated/stored by storage.ingest_upload().
"""

import logging

from flask import current_app, jsonify, request
from werkzeug.exceptions import RequestEntityTooLarge

from application.admin.fonts import storage
from application.admin.fonts.sockethandlers import emit_fonts, push_fonts_to_screens
from application.utils.fonts import MAX_FONT_SIZE, serialize_font

logger = logging.getLogger(__name__)

# Room for the multipart framing and the small text fields around the file.
_MULTIPART_OVERHEAD = 1024 * 1024


def register_font_routes(app, db):
    from application.admin.auth.routes import require_http_right, require_jwt_auth

    @app.route('/admin/api/fonts/upload', methods=['POST'])
    @require_jwt_auth(app)
    @require_http_right(app, 'designs.edit')
    def admin_fonts_upload():
        request.max_content_length = MAX_FONT_SIZE + _MULTIPART_OVERHEAD
        too_large = jsonify({
            'success': False,
            'error': f'Font file is too large (max {MAX_FONT_SIZE // (1024 * 1024)} MB).',
        }), 413
        try:
            upload = request.files.get('file')
            form = request.form
        except RequestEntityTooLarge:
            return too_large
        if upload is None or not upload.filename:
            return jsonify({'success': False, 'error': 'No file provided'}), 400

        try:
            upload.stream.flush()  # ingest_upload reads the staged file by path
            font = storage.ingest_upload(
                db,
                current_app.config,
                staged_path=upload.stream.name,
                filename=upload.filename,
                raw_name=form.get('name', ''),
            )
        except storage.FontUploadError as error:
            return jsonify({'success': False, 'error': str(error)}), error.status
        except Exception:
            db.session.rollback()
            from application.socketio_handlers.actions import new_error_reference, unexpected_error_message
            reference = new_error_reference()
            logger.exception('font upload failed (reference %s)', reference)
            return jsonify({'success': False, 'error': f'Upload failed. {unexpected_error_message(reference)}',
                            'error_ref': reference}), 500
        finally:
            upload.close()

        payload = serialize_font(font)
        socketio = current_app.extensions.get('socketio')
        if socketio is not None:
            emit_fonts(socketio, db)
            push_fonts_to_screens(socketio, current_app._get_current_object(), db)
        return jsonify({'success': True, 'id': font.id, 'font': payload})
