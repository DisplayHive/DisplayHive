"""Static files: uploaded media and custom fonts, the screen bundle and its assets, logos, favicons."""

import os

from flask import Blueprint, current_app, request, send_from_directory

from application.web import PROJECT_ROOT

bp = Blueprint('static_files', __name__)

_DIST_ADMIN = PROJECT_ROOT / 'dist' / 'admin'
_DIST_SCREEN = PROJECT_ROOT / 'dist' / 'screen'
_SCREEN_ASSETS = PROJECT_ROOT / 'frontends' / 'screen' / 'assets'


# Media live in DATA_DIR (see application/core/paths.py), not in the static folder,
# but keep their /static/… URLs — stored content references them. More specific
# than Flask's own /static/<path:filename>, so these win.
@bp.route('/static/media/<path:filename>')
def static_media(filename):
    return send_from_directory(current_app.config['MEDIA_FOLDER'], filename)


@bp.route('/static/media_previews/<path:filename>')
def static_media_previews(filename):
    return send_from_directory(current_app.config['PREVIEW_FOLDER'], filename)


@bp.route('/static/media_renditions/<path:filename>')
def static_media_renditions(filename):
    return send_from_directory(current_app.config['MEDIA_RENDITIONS_FOLDER'], filename)


@bp.route('/fonts/<path:filename>')
def custom_font(filename):
    """Serve an uploaded font file, keyed by an existing Font row.

    The DB row is the allowlist: arbitrary or orphaned files in DATA_DIR/fonts
    are never served. Responses carry ``Access-Control-Allow-Origin: *`` because
    admin preview iframes are sandboxed without allow-same-origin (opaque
    origin); font files are public, non-secret assets. Stored filenames are
    server-generated (with a random suffix), so they can be cached as immutable.
    """
    from application.models import Font, db
    from application.utils.fonts import FONT_MIME_TYPES

    font = db.session.execute(db.select(Font).where(Font.filename == filename)).scalar_one_or_none()
    if font is None:
        return 'Not Found', 404
    mimetype = FONT_MIME_TYPES.get(font.format) or 'application/octet-stream'
    response = send_from_directory(
        current_app.config['FONTS_FOLDER'], font.filename, mimetype=mimetype, max_age=31536000,
    )
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Cross-Origin-Resource-Policy'] = 'cross-origin'
    response.headers['Cache-Control'] = 'public, max-age=31536000, immutable'
    return response


@bp.route('/static/icons/<path:filename>')
def static_icons(filename):
    """Installed icon libraries (application/admin/icons/libraries.py). The two index files change when a
    library is installed or removed, so the browser asks again each time; the SVG files do not."""
    response = send_from_directory(current_app.config['ICON_LIBRARIES_FOLDER'], filename)
    if filename in ('manifest.json', 'libraries.json'):
        response.headers['Cache-Control'] = 'no-cache'
    elif filename.endswith('.svg'):
        # The files are sanitised on installation; this keeps one opened as a page from running anything.
        response.headers['Content-Security-Policy'] = "default-src 'none'; style-src 'unsafe-inline'; sandbox"
    return response


@bp.route('/dist/screen/<path:filename>')
def screen_dist(filename):
    """Serve the compiled screen TypeScript bundle from dist/screen/."""
    return send_from_directory(_DIST_SCREEN, filename)


@bp.route('/screen-sw.js')
def screen_service_worker():
    """The screen's service worker (frontends/screen/ts/sw), at the root so its scope is the whole site.

    Never cached by the browser itself: a new release is noticed on the next page load. The page
    asks for it as ``/screen-sw.js?v=<ASSET_VERSION>``; the version is for the worker, not for caching.
    """
    response = send_from_directory(_DIST_SCREEN, 'sw.js', mimetype='text/javascript')
    response.headers['Cache-Control'] = 'no-cache'
    response.headers['Service-Worker-Allowed'] = '/'
    return response


@bp.route('/screen/assets/<path:filename>')
def screen_assets(filename):
    """Serve static screen assets (CSS etc.) directly from source, not via dist."""
    return send_from_directory(_SCREEN_ASSETS, filename)


@bp.route('/logo_wh.png')
def logo():
    """The application logo, from the admin dist folder (also at the root path)."""
    return send_from_directory(_DIST_ADMIN, 'logo_wh.png')


@bp.route('/logo_bl.png')
def logo_bl():
    """The dark/colour logo, from the admin dist folder."""
    return send_from_directory(_DIST_ADMIN, 'logo_bl.png')


# Browsers request /favicon.ico regardless of the page's path; the other sizes
# are linked from index.html directly.
@bp.route('/favicon.ico')
@bp.route('/favicon-32x32.png')
@bp.route('/favicon-16x16.png')
@bp.route('/apple-touch-icon.png')
def favicon():
    return send_from_directory(_DIST_ADMIN, os.path.basename(request.path))
