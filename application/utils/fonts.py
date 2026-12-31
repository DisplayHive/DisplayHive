"""User-uploaded webfont helpers: validation, storage naming and @font-face CSS.

Uploaded fonts live under ``DATA_DIR/fonts`` (``FONTS_FOLDER``, see
application/core/paths.py) and are served by the ``/fonts/<filename>`` route in
application/web/static_routes.py. That route only serves files named by an
existing Font row, so the database is the allowlist and an orphaned or imported
file on disk is never reachable. Responses carry a permissive CORS header
because the sandboxed admin preview iframes have an opaque origin and still
need to load them.

Validation is deliberately stricter than "extension matches":

  * only TTF/OTF/WOFF/WOFF2 are accepted (no SVG fonts / EOT);
  * the file's magic bytes must match its extension, so a renamed HTML/JS
    file is rejected before it ever touches disk;
  * the family name is restricted to characters that are safe inside a
    single-quoted CSS string (no quotes, backslashes, braces or semicolons);
  * CSS output additionally escapes the name and filename defensively, so a row
    inserted by a hand-edited export can never break out of the rule.
"""

import os
import re
from uuid import uuid4

FONT_EXTENSION_FORMATS = {
    '.ttf': 'truetype',
    '.otf': 'opentype',
    '.woff': 'woff',
    '.woff2': 'woff2',
}
FONT_FORMATS = frozenset(FONT_EXTENSION_FORMATS.values())
FONT_FORMAT_EXTENSIONS = {v: k for k, v in FONT_EXTENSION_FORMATS.items()}
FONT_MIME_TYPES = {
    'truetype': 'font/ttf',
    'opentype': 'font/otf',
    'woff': 'font/woff',
    'woff2': 'font/woff2',
}
MAX_FONT_SIZE = 10 * 1024 * 1024  # 10 MiB
FONT_NAME_MAX_LENGTH = 100

# Letters/digits/underscore, then letters/digits/underscore/space/dot/plus/
# parentheses/hyphen. Deliberately excludes quotes, backslash, comma, colon,
# semicolon, at-sign, braces, angle brackets and slashes.
_FONT_NAME_RE = re.compile(r'^[\w][\w .+()\-]*$', re.UNICODE)
_SLUG_RE = re.compile(r'[^a-z0-9]+')
_IMPORT_FILENAME_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]*$')


def detect_font_format(data):
    """Return the font format implied by *data*'s magic bytes, or None.

    Recognises SFNT TrueType (``\\0\\x01\\0\\0`` / ``true`` / ``typ1``),
    OpenType/CFF (``OTTO``), WOFF (``wOFF``) and WOFF2 (``wOF2``). Requires
    at least a full header's worth of bytes for the format.
    """
    if not isinstance(data, (bytes, bytearray)) or len(data) < 12:
        return None
    magic = bytes(data[:4])
    if magic in (b'\x00\x01\x00\x00', b'true', b'typ1'):
        return 'truetype'
    if magic == b'OTTO':
        return 'opentype'
    if magic == b'wOFF' and len(data) >= 44:
        return 'woff'
    if magic == b'wOF2' and len(data) >= 48:
        return 'woff2'
    return None


def validate_font_upload(filename, data, max_size=MAX_FONT_SIZE):
    """Validate an uploaded font's extension, size and magic bytes.

    Returns ``(format, error)`` — ``error`` is None on success, otherwise
    ``format`` is None. Checks are ordering-independent of the client's
    claimed MIME type: only the filename extension and the actual bytes
    matter.
    """
    ext = os.path.splitext(filename or '')[1].lower()
    expected = FONT_EXTENSION_FORMATS.get(ext)
    if not expected:
        return None, 'Unsupported font file type. Use .ttf, .otf, .woff or .woff2.'
    if not data:
        return None, 'Font file is empty.'
    if max_size is not None and len(data) > max_size:
        return None, f'Font file is too large (max {max_size // (1024 * 1024)} MB).'
    detected = detect_font_format(data)
    if not detected:
        return None, 'File content is not a valid font.'
    if detected != expected:
        return None, 'File extension does not match the font content.'
    return detected, None


def clean_original_filename(filename):
    """Return a display-only, path-free, printable original filename."""
    base = os.path.basename((filename or '').replace('\\', '/'))
    base = ''.join(ch for ch in base if ch.isprintable()).strip()
    return (base[:255] or 'font')


def normalize_font_name(raw_name, fallback_filename=None):
    """Validate/normalize the CSS font-family name for an upload.

    If *raw_name* is blank, derives one from *fallback_filename*'s stem
    (sanitising disallowed characters to spaces). Returns ``(name, error)``.
    """
    name = (raw_name or '').strip()
    if not name and fallback_filename:
        stem = os.path.splitext(clean_original_filename(fallback_filename))[0]
        cleaned = re.sub(r'[^\w .+()\-]+', ' ', stem, flags=re.UNICODE).strip()
        name = cleaned[:FONT_NAME_MAX_LENGTH].strip() or 'Custom Font'
    if not name:
        return None, 'Font name is required.'
    if len(name) > FONT_NAME_MAX_LENGTH:
        return None, f'Font name is too long (max {FONT_NAME_MAX_LENGTH} characters).'
    if not _FONT_NAME_RE.match(name):
        return None, (
            "Font name contains unsupported characters. Use letters, numbers, "
            "spaces, dots, dashes, underscores, '+' or parentheses."
        )
    return name, None


def build_stored_font_filename(family_name, fmt, taken=None):
    """Return a unique, URL-safe stored filename for a font upload.

    *taken* is an optional set of filenames already in use (database rows and
    files in the fonts folder); the result is added to it when given, so a
    batch of imports cannot hand out the same name twice.
    """
    ext = FONT_FORMAT_EXTENSIONS[fmt]
    slug = _SLUG_RE.sub('-', (family_name or '').lower()).strip('-')[:40] or 'font'
    while True:
        candidate = f'{slug}-{uuid4().hex[:12]}{ext}'
        if taken is None:
            return candidate
        if candidate not in taken:
            taken.add(candidate)
            return candidate


def sanitize_imported_font_filename(raw_filename):
    """Return ``(safe basename, format)`` from an imported Font row, or ``(None, None)``.

    Exported filenames are server-generated (``<slug>-<hex>.<ext>``), but an
    import file is user-controlled JSON: keep only a plain basename with an
    allowed font extension so it can never traverse directories. The returned
    name is only used to find the file in the archive; the stored file always
    gets a fresh server-generated name (see importexport/fonts.py).
    """
    base = os.path.basename((raw_filename or '').replace('\\', '/'))
    if base and _IMPORT_FILENAME_RE.match(base) and '..' not in base:
        ext = os.path.splitext(base)[1].lower()
        fmt = FONT_EXTENSION_FORMATS.get(ext)
        if fmt:
            return base, fmt
    return None, None


def _css_single_quoted(value):
    """Escape *value* for safe interpolation inside CSS single quotes."""
    return (
        str(value)
        .replace('\\', '\\\\')
        .replace("'", "\\'")
        .replace('\r', ' ')
        .replace('\n', ' ')
    )


def font_family_css(name):
    """CSS ``font-family`` value stored by the admin dropdown for a custom font."""
    return f"'{_css_single_quoted(name)}', sans-serif"


def font_file_url(font):
    """Public URL of a Font row's file (served by the /fonts route)."""
    return f'/fonts/{font.filename}'


def text_references_font(text, name):
    """True when *text* (CSS, a style value or content HTML) refers to a font *name*."""
    if not text or not name:
        return False
    return (
        font_family_css(name) in text
        or f"'{name}'" in text
        or f'"{name}"' in text
    )


def font_face_css(font):
    """Build one ``@font-face`` rule for a Font row (duck-typed attributes)."""
    fmt = getattr(font, 'format', None)
    if fmt not in FONT_FORMATS:
        fmt = 'truetype'
    family = _css_single_quoted(getattr(font, 'name', '') or '')
    url = _css_single_quoted(font_file_url(font))
    return (
        '@font-face {\n'
        f"  font-family: '{family}';\n"
        f"  src: url('{url}') format('{fmt}');\n"
        '  font-weight: normal;\n'
        '  font-style: normal;\n'
        '  font-display: swap;\n'
        '}'
    )


def font_faces_css(fonts):
    """Join ``@font-face`` rules for *fonts*; blank rows are skipped."""
    blocks = []
    for font in fonts or []:
        if not getattr(font, 'name', None) or not getattr(font, 'filename', None):
            continue
        blocks.append(font_face_css(font))
    return '\n\n'.join(blocks)


def render_font_faces_css(db):
    """Return the ``@font-face`` CSS block for every uploaded Font, or ''."""
    from application.models import Font

    fonts = db.session.execute(db.select(Font).order_by(Font.name, Font.id)).scalars().all()
    return font_faces_css(fonts)


def serialize_font(font):
    """JSON-friendly dict for the admin fonts list/dialog."""
    return {
        'id': font.id,
        'name': font.name,
        'filename': font.filename,
        'original_filename': font.original_filename or '',
        'format': font.format,
        'file_size': font.file_size,
        'created_at': font.created_at.isoformat() if getattr(font, 'created_at', None) else None,
        'url': font_file_url(font),
        'css_value': font_family_css(font.name),
    }
