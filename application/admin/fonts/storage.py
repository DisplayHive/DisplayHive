"""Turning an uploaded font file into a Font row.

Uploads arrive as an HTTP multipart request (routes.py), streamed by
Werkzeug's DataDirRequest into the staging directory. This module validates
the file (extension, size, magic bytes), stores it under a server-generated
unique filename in DATA_DIR/fonts and creates the database row. The original
client filename is kept only as display text (``original_filename``) and
never touches the filesystem.
"""

import logging
import os
import threading

from application.core.timeutil import utcnow_naive
from application.utils.fonts import (
    MAX_FONT_SIZE,
    build_stored_font_filename,
    clean_original_filename,
    normalize_font_name,
    validate_font_upload,
)

logger = logging.getLogger(__name__)

# The process umask, read once at import (reading it means setting it).
_UMASK = os.umask(0)
os.umask(_UMASK)

# Serialises the duplicate-name check + write + row insert: the app is one
# process with many request threads, and two uploads of the same family name
# must not both pass the check.
_upload_lock = threading.Lock()


class FontUploadError(Exception):
    """An upload that can't be accepted. ``str(e)`` is safe to show the uploader;
    *status* is the HTTP status to answer with."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def _write_new_file(fonts_folder: str, filename: str, data: bytes) -> str:
    """Write *data* to a new file in *fonts_folder* (never overwriting one)."""
    os.makedirs(fonts_folder, exist_ok=True)
    target = os.path.join(fonts_folder, filename)
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, 'wb') as handle:
            handle.write(data)
        os.chmod(target, 0o666 & ~_UMASK)
    except Exception:
        try:
            os.remove(target)
        except OSError:
            pass
        raise
    return target


def ingest_upload(db, config, staged_path: str, filename: str, raw_name: str = ''):
    """Validate the staged file and store it as a Font; returns the Font row.

    *config* is the Flask app config (FONTS_FOLDER). Raises FontUploadError for
    anything the uploader should be told about.
    """
    from application.models import Font

    fonts_folder = config['FONTS_FOLDER']
    original_name = filename or ''
    if not original_name or not os.path.isfile(staged_path):
        raise FontUploadError('No file provided')
    file_size = os.path.getsize(staged_path)
    if file_size > MAX_FONT_SIZE:
        raise FontUploadError(f'Font file is too large (max {MAX_FONT_SIZE // (1024 * 1024)} MB).', status=413)
    with open(staged_path, 'rb') as handle:
        data = handle.read(MAX_FONT_SIZE + 1)
    fmt, error = validate_font_upload(original_name, data)
    if error:
        logger.warning('font upload rejected: filename=%r error=%s', original_name, error)
        raise FontUploadError(error)

    name, name_error = normalize_font_name(raw_name, fallback_filename=original_name)
    if name_error:
        raise FontUploadError(name_error)

    with _upload_lock:
        existing = db.session.execute(db.select(Font)).scalars().all()
        if any((f.name or '').lower() == name.lower() for f in existing):
            raise FontUploadError(f'A font named "{name}" already exists.')

        taken = {f.filename for f in existing if f.filename}
        if os.path.isdir(fonts_folder):
            taken.update(os.listdir(fonts_folder))
        stored_filename = build_stored_font_filename(name, fmt, taken)
        path = None
        try:
            path = _write_new_file(fonts_folder, stored_filename, data)
            font = Font(
                name=name,
                filename=stored_filename,
                original_filename=clean_original_filename(original_name),
                format=fmt,
                file_size=len(data),
                created_at=utcnow_naive(),
            )
            db.session.add(font)
            db.session.commit()
        except Exception:
            db.session.rollback()
            if path:
                try:
                    os.remove(path)
                except OSError:
                    pass
            raise

    logger.info("font upload saved id=%s name=%r filename=%r", font.id, font.name, stored_filename)
    return font
