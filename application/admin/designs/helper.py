"""Helpers for admin Designs page (server-side).

Provides helper to emit the designs list payload to admin clients.
"""

import json
import logging
import re
from typing import Optional

from application.models import Design

logger = logging.getLogger(__name__)

DEFAULT_COLOR_PREFIX = '@default:'


def _design_default_colors(design) -> list:
    """Parse *design*'s default_colors JSON, [] on any failure."""
    try:
        colors = json.loads(getattr(design, 'default_colors', '') or '[]')
        return colors if isinstance(colors, list) else []
    except (ValueError, TypeError):
        return []


def resolve_default_color(design, value):
    """Resolve a possibly-referencing color *value* against *design*'s
    palette (see Design.default_colors). A reference looks like
    "@default:<id>" — anything else (a literal color, blank, None) passes
    through unchanged. An id that no longer exists in the palette (the
    color was deleted) resolves to '' (treated as unset), same as a blank
    literal value.
    """
    if not isinstance(value, str) or not value.startswith(DEFAULT_COLOR_PREFIX):
        return value
    color_id = value[len(DEFAULT_COLOR_PREFIX):]
    for c in _design_default_colors(design):
        if isinstance(c, dict) and c.get('id') == color_id:
            return c.get('hex') or ''
    return ''


def resolve_default_colors_deep(value, design):
    """Recursively resolve "@default:<id>" references anywhere inside
    *value* (a background_effect_settings-shaped structure: a dict of
    scalars/lists of strings) against *design*'s palette. Non-string,
    non-list-of-string values pass through untouched.
    """
    if isinstance(value, dict):
        return {k: resolve_default_colors_deep(v, design) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve_default_colors_deep(v, design) for v in value]
    if isinstance(value, str):
        return resolve_default_color(design, value)
    return value


def emit_designs_update(socketio, app, db, room: Optional[str] = None):
    """Build a minimal designs payload and emit to clients.

    Payload shape: {'data': [ {id, name, description, isDefault}, ... ]}
    """
    try:
        all_designs = db.session.execute(db.select(Design)).scalars().all()
        designs = [
            {
                'id': d.id,
                'name': d.name,
                'description': d.description or '',
                'isDefault': bool(getattr(d, 'isDefault', False)),
            }
            for d in all_designs
        ]

        payload = {'data': designs}
        socketio.emit('displayhive:admin:stc:upd_designs', payload, room=room or 'admins')
    except Exception:
        logger.exception("Error emitting designs update")


def render_container_style_css(db, design) -> str:
    """Assemble `.dh-container-<id> { ... }` rules from this Design's stored
    per-container style overrides (DesignContainerStyle).

    Properties with a blank/whitespace-only value are skipped entirely
    (not rendered as `prop: ;`) — that's how a property is "unset" here.
    A value referencing a default color (see resolve_default_color) is
    resolved against *design*'s palette before rendering. Returns '' if
    the Design has no overrides at all.
    """
    from application.models import DesignContainerStyle

    rows = db.session.execute(
        db.select(DesignContainerStyle)
        .where(DesignContainerStyle.design_id == design.id)
        .order_by(DesignContainerStyle.contentcontainer_id, DesignContainerStyle.id)
    ).scalars().all()

    by_container: dict = {}
    for row in rows:
        value = resolve_default_color(design, (row.value or '').strip())
        if not value:
            continue
        by_container.setdefault(row.contentcontainer_id, []).append((row.property, value))

    if not by_container:
        return ''

    blocks = []
    for container_id, props in by_container.items():
        decls = '\n'.join(f'  {prop}: {value};' for prop, value in props)
        blocks.append(f'.dh-container-{container_id} {{\n{decls}\n}}')
    return '\n\n'.join(blocks)


def render_global_style_css(db, design, override=None) -> str:
    """Assemble a single `.dh-container { ... }` rule from this Design's
    stored global style overrides (DesignGlobalStyle) — every container div
    carries this shared class, so it applies everywhere at once.

    Same blank-value-means-unset and default-color-reference-resolution
    behavior as render_container_style_css(). Returns '' if the Design has
    no global overrides at all.

    *override*: a ``{property: value}`` dict used instead of the stored rows (the Design dialog's live preview of
    values that are not saved yet).
    """
    from application.models import DesignGlobalStyle

    if override is None:
        rows = db.session.execute(
            db.select(DesignGlobalStyle)
            .where(DesignGlobalStyle.design_id == design.id)
            .order_by(DesignGlobalStyle.id)
        ).scalars().all()
        pairs = [(row.property, row.value) for row in rows]
    else:
        pairs = [(prop, value) for prop, value in override.items() if clean_style_pair(prop, value)]

    props = []
    for prop, raw in pairs:
        value = resolve_default_color(design, (raw or '').strip())
        if value:
            props.append((prop, value))
    if not props:
        return ''

    decls = '\n'.join(f'  {prop}: {value};' for prop, value in props)
    return f'.dh-container {{\n{decls}\n}}'


def gradient_css_value(gradient, design=None) -> str:
    """Return this Gradient's CSS function value, covering the three
    widely-supported gradient functions and their `repeating-` variants:

      linear-gradient(<angle>deg, <stops>)
      radial-gradient(<shape> <size> at <x>% <y>%, <stops>)
      conic-gradient(from <angle>deg at <x>% <y>%, <stops>)

    `shape`/`size` are blank-safe (CSS just uses its own default — ellipse
    farthest-corner — when omitted). Each stop's `opacity` (0-100, defaults
    to 100/opaque) becomes an 8-digit hex alpha channel — without it, a
    gradient with no transparent stops always completely hides any gradient
    layers listed after it, since CSS stacks background-image layers with
    the first-listed one on top. Returns '' if the gradient has fewer than
    two stops (a gradient needs at least two) or an unknown type.

    A stop's `color` may be a fallback next to a `ref: {design_id, color_id}`
    pointing at a Default Color — since a Gradient is shared across Designs,
    that live link only applies when rendering for the same Design it was
    picked in (`ref.design_id == design.id`); any other Design (or if the
    referenced color was since deleted) uses the stored `color` fallback.
    """
    import json

    if not gradient or not gradient.stops:
        return ''
    try:
        stops = json.loads(gradient.stops)
    except (ValueError, TypeError):
        return ''
    if not isinstance(stops, list) or len(stops) < 2:
        return ''

    def _stop_color(s):
        color = str(s.get('color', '#000000'))
        ref = s.get('ref')
        if design is not None and isinstance(ref, dict) and ref.get('design_id') == design.id:
            resolved = resolve_default_color(design, f"{DEFAULT_COLOR_PREFIX}{ref.get('color_id')}")
            if resolved:
                color = resolved
        opacity = s.get('opacity', 100)
        try:
            opacity = float(opacity)
        except (TypeError, ValueError):
            opacity = 100
        if opacity >= 100 or not color.startswith('#') or len(color) != 7:
            return color
        alpha = round(max(0, min(100, opacity)) / 100 * 255)
        return f'{color}{alpha:02x}'

    stop_str = ', '.join(f"{_stop_color(s)} {s.get('position', 0)}%" for s in stops)
    prefix = 'repeating-' if gradient.repeating else ''
    gtype = gradient.type or 'linear'
    x = gradient.position_x if gradient.position_x is not None else 50
    y = gradient.position_y if gradient.position_y is not None else 50

    if gtype == 'linear':
        return f'{prefix}linear-gradient({int(gradient.angle or 0)}deg, {stop_str})'

    if gtype == 'radial':
        shape_size = ' '.join(p for p in (gradient.shape or '', gradient.size or '') if p)
        head = f'{shape_size} at {x}% {y}%'.strip()
        return f'{prefix}radial-gradient({head}, {stop_str})'

    if gtype == 'conic':
        return f'{prefix}conic-gradient(from {int(gradient.angle or 0)}deg at {x}% {y}%, {stop_str})'

    return ''


_STYLE_PROP_RE = re.compile(r'^[a-z][a-z-]*$')
# Values are written verbatim into `.dh-container-<id> { prop: value; }`, so
# anything that could close the rule or pull in external resources is dropped.
_STYLE_VALUE_FORBIDDEN = re.compile(r'[{};<>\\]|/\*|url\(|@import', re.IGNORECASE)


def clean_style_pair(prop, value) -> bool:
    """Is (*prop*, *value*) safe to write into a ``.dh-container { prop: value; }`` rule?"""
    return (isinstance(prop, str) and bool(_STYLE_PROP_RE.match(prop))
            and (value is None or (isinstance(value, str) and not _STYLE_VALUE_FORBIDDEN.search(value))))


def upsert_container_styles(db, design_id: int, contentcontainer_id: int, styles: dict) -> None:
    """Upsert every (property, value) pair for one container on one Design.

    A blank value deletes that property's row (the UI's "not set") instead
    of storing an empty string. Does not commit — the caller does. Shared by
    the Designs page and the Layout editor's "Container Design" card.
    """
    from application.models import DesignContainerStyle

    existing = {
        row.property: row
        for row in db.session.execute(
            db.select(DesignContainerStyle).where(
                DesignContainerStyle.design_id == design_id,
                DesignContainerStyle.contentcontainer_id == contentcontainer_id,
            )
        ).scalars().all()
    }
    for prop, value in styles.items():
        value = (value or '').strip()
        if not _STYLE_PROP_RE.match(prop or '') or _STYLE_VALUE_FORBIDDEN.search(value):
            continue
        row = existing.get(prop)
        if not value:
            if row:
                db.session.delete(row)
            continue
        if row:
            row.value = value
            db.session.add(row)
        else:
            db.session.add(DesignContainerStyle(
                design_id=design_id, contentcontainer_id=contentcontainer_id,
                property=prop, value=value,
            ))


INDICATOR_DEFAULT_COLOR = '#ffffff'
INDICATOR_DEFAULT_HEIGHT = 0.8   # vh
INDICATOR_MAX_HEIGHT = 10.0      # vh
_INDICATOR_COLOR_RE = re.compile(r'^(#[0-9a-fA-F]{3,8}|@default:[\w-]+|[a-zA-Z]{3,20})$')


def clean_indicator_color(value) -> Optional[str]:
    """A valid indicator colour (hex, named colour or "@default:<id>" palette
    reference) or None — nothing else is ever stored or sent to screens."""
    value = (value or '').strip() if isinstance(value, str) else ''
    return value if value and _INDICATOR_COLOR_RE.match(value) else None


def clean_indicator_height(value) -> Optional[float]:
    """Indicator height in vh, clamped to 0.1…10; None if not a number."""
    try:
        h = float(value)
    except (TypeError, ValueError):
        return None
    if h != h:  # NaN
        return None
    return round(min(max(h, 0.1), INDICATOR_MAX_HEIGHT), 2)


def clean_indicator_direction(value) -> Optional[str]:
    return value if value in ('ltr', 'rtl') else None


TRANSITION_TYPES = (
    # light (opacity, transform), medium (clip-path), heavy (masks, filters, 3D)
    'fade', 'slide', 'push-fade', 'bounce', 'cover', 'reveal', 'parallax', 'stack', 'zoom-in', 'zoom-out',
    'rotate', 'hinge', 'skew',
    'wipe', 'diagonal', 'split-open', 'split-close', 'circle', 'corner-circle', 'diamond', 'box',
    'blinds', 'flash', 'flip', 'cube', 'blur', 'glitch',
    # a random pick per scene change / per container, limited to light, to light and medium, or unlimited
    'random-light', 'random-medium', 'random', 'random-container-light', 'random-container-medium', 'random-container',
)
TRANSITION_DIRECTIONS = ('left', 'right', 'up', 'down')
TRANSITION_SCOPES = ('container', 'slide')
TRANSITION_STAGGERS = ('order', 'top-bottom', 'left-right', 'centre-out', 'random')
TRANSITION_DEFAULT_DURATION_MS = 600
TRANSITION_MAX_DURATION_MS = 5000


def clean_transition(value) -> Optional[str]:
    """A known transition type, or None (no transition)."""
    return value if value in TRANSITION_TYPES else None


def clean_transition_direction(value) -> Optional[str]:
    return value if value in TRANSITION_DIRECTIONS else None


def clean_transition_scope(value) -> Optional[str]:
    return value if value in TRANSITION_SCOPES else None


def clean_transition_stagger(value) -> Optional[str]:
    return value if value in TRANSITION_STAGGERS else None


def clean_transition_duration(value) -> Optional[int]:
    """Duration in ms, clamped to 100…5000; None if not a number."""
    try:
        ms = float(value)
    except (TypeError, ValueError):
        return None
    if ms != ms:  # NaN
        return None
    return int(min(max(ms, 100), TRANSITION_MAX_DURATION_MS))


def transition_payload(design) -> dict:
    """The transition config sent to screens: {type ('none' when unset), direction, duration_ms, sequential, unchanged, scope, stagger}."""
    return {
        'type': clean_transition(getattr(design, 'transition', None)) or 'none',
        'direction': clean_transition_direction(getattr(design, 'transition_direction', None)) or 'left',
        'duration_ms': clean_transition_duration(getattr(design, 'transition_duration_ms', None))
                       or TRANSITION_DEFAULT_DURATION_MS,
        'sequential': bool(getattr(design, 'transition_sequential', False)),
        'unchanged': bool(getattr(design, 'transition_unchanged', False)),
        'scope': clean_transition_scope(getattr(design, 'transition_scope', None)) or 'container',
        'stagger': clean_transition_stagger(getattr(design, 'transition_stagger', None)) or 'none',
    }


def indicator_payload(design) -> dict:
    """The progress-indicator config sent to screens: {enabled, color (resolved
    to a literal), height (vh), direction}. Disabled when there is no design."""
    if design is None:
        return {'enabled': False, 'color': INDICATOR_DEFAULT_COLOR, 'height': INDICATOR_DEFAULT_HEIGHT, 'direction': 'ltr'}
    color = resolve_default_color(design, clean_indicator_color(getattr(design, 'indicator_color', None)) or '')
    return {
        'enabled': bool(getattr(design, 'indicator_enabled', False)),
        'color': clean_indicator_color(color) or INDICATOR_DEFAULT_COLOR,
        'height': clean_indicator_height(getattr(design, 'indicator_height', None)) or INDICATOR_DEFAULT_HEIGHT,
        'direction': clean_indicator_direction(getattr(design, 'indicator_direction', None)) or 'ltr',
    }


_ACTIVE = object()


def build_design_payload(db, design=_ACTIVE, *, global_styles=None, gradient_ids=None) -> dict:
    """Assemble the same `{name, html, css, background_effect}` shape pushed
    to screens as `upd_content`'s `design` field — the currently active/
    default Design's HTML, its fully-layered CSS (@font-face rules for
    uploaded custom fonts, global/container styles, Backdrop, then its own
    hand-written CSS last), and its animated background effect (if any).

    Also used by the admin Layout editor to preview the active Design behind
    the container-positioning canvas — see
    application/admin/layouts/sockethandlers.py's get_design_preview.

    *design* picks another one (or an unsaved one, as the Design dialog's live preview does); by default it
    is the active Design. *global_styles* (``{property: value}``) and *gradient_ids* replace the stored
    global styles and applied gradients (the dialog's values that are not saved yet).
    """
    from application.utils.design import get_default_design
    from application.utils.fonts import render_font_faces_css

    if design is _ACTIVE:
        design = get_default_design(db)

    # CSS precedence, low to high (all layers are equal-specificity single-
    # class/element selectors, so source order breaks the tie): @font-face
    # rules for uploaded custom fonts, global overrides, then per-container
    # overrides, then the Backdrop (gradients/image/color), then the Design's
    # own hand-written CSS last — so a plain CSS edit always wins, a
    # per-container tweak beats a global default, and an unset property just
    # falls through to whatever's beneath it.
    css_layers = []
    font_faces_css = render_font_faces_css(db)
    if font_faces_css:
        css_layers.append(font_faces_css)
    if design is not None:
        global_style_css = render_global_style_css(db, design, global_styles)
        if global_style_css:
            css_layers.append(global_style_css)
        container_style_css = render_container_style_css(db, design)
        if container_style_css:
            css_layers.append(container_style_css)
        backdrop_css = render_backdrop_css(db, design, gradient_ids)
        if backdrop_css:
            css_layers.append(backdrop_css)
    base_css = getattr(design, 'css', '') or ''
    if base_css:
        css_layers.append(base_css)
    css = '\n\n'.join(css_layers)

    design_payload = {
        'name': getattr(design, 'name', '') or '',
        'html': getattr(design, 'html', '') or '',
        'css': css,
        # Raw palette (list of {id, name, hex}) — render paths ignore this,
        # but the admin's icon-color picker offers it as quick-pick swatches
        # and needs to resolve its own "@default:<id>" refs for the preview.
        'default_colors': _design_default_colors(design) if design is not None else [],
        # Progress bar along the bottom of the screen (see frontends/screen indicator.ts)
        'indicator': indicator_payload(design),
        # Animation between the contents of a container (see frontends/screen transitions.ts)
        'transition': transition_payload(design),
    }

    # Animated canvas background effect: not representable as CSS (see
    # Design.background_effect comment), so it's handed to the caller as
    # data — effect key + its opaque settings object — rather than baked
    # into `css` above. Malformed settings JSON degrades to an empty object
    # rather than breaking the whole payload.
    effect_key = (getattr(design, 'background_effect', '') or '').strip()
    if effect_key:
        effect_settings = {}
        raw_settings = getattr(design, 'background_effect_settings', '') or ''
        if raw_settings:
            try:
                effect_settings = json.loads(raw_settings)
            except (ValueError, TypeError):
                effect_settings = {}
        if effect_settings:
            effect_settings = resolve_default_colors_deep(effect_settings, design)
        design_payload['background_effect'] = {
            'name': effect_key,
            'settings': effect_settings,
        }
    else:
        design_payload['background_effect'] = None

    return design_payload


def render_backdrop_css(db, design, gradient_ids=None) -> str:
    """Assemble the single `body { ... }` rule for a Design's Backdrop:
    background-color, plus a background-image stack of every applied
    Gradient (in their configured order, frontmost first) followed by the
    Backdrop's own background image as the bottommost layer.

    All three pieces (color, gradients, image) must be combined into one
    `body` rule rather than emitted as separate rules — CSS only keeps the
    *last* `background-image` declaration for a given selector, so a
    separate gradient rule and a separate image rule at equal specificity
    would make the later one silently discard the earlier one instead of
    layering. Returns '' if the Design has nothing configured at all.
    """
    from application.models import DesignGradient, Gradient

    rows = db.session.execute(
        db.select(Gradient)
        .join(DesignGradient, DesignGradient.gradient_id == Gradient.id)
        .where(DesignGradient.design_id == design.id)
        .order_by(DesignGradient.order, DesignGradient.id)
    ).scalars().all()

    if gradient_ids is not None:        # the dialog's unsaved choice, in its order
        rows = [g for g in (db.session.get(Gradient, int(i)) for i in gradient_ids if str(i).lstrip('-').isdigit()) if g]

    layers = [v for v in (gradient_css_value(g, design) for g in rows) if v]

    color = resolve_default_color(design, (getattr(design, 'background_color', '') or '').strip())

    image_url = (getattr(design, 'background_image_url', '') or '').strip()
    if image_url:
        # CSS has no native opacity for just a background-image, so a value
        # below 100 is faked with a translucent overlay of background_color
        # (black if unset) layered directly on top of the image — 0% opacity
        # fully hides it behind that overlay, 100% adds no overlay at all.
        opacity = getattr(design, 'background_opacity', None)
        opacity = 100 if opacity is None else opacity
        if opacity < 100:
            blend = color if color.startswith('#') and len(color) == 7 else '#000000'
            alpha = round(max(0, min(100, 100 - opacity)) / 100 * 255)
            overlay_color = f'{blend}{alpha:02x}'
            layers.append(f'linear-gradient({overlay_color}, {overlay_color})')
        layers.append(f'url("{image_url}")')

    decls = []
    if color:
        decls.append(f'  background-color: {color};')
    repeat = (getattr(design, 'background_repeat', '') or '').strip()
    if repeat:
        decls.append(f'  background-repeat: {repeat};')
    size = (getattr(design, 'background_size', '') or '').strip()
    if size:
        decls.append(f'  background-size: {size};')
    if layers:
        decls.append('  background-image: ' + ', '.join(layers) + ';')

    if not decls:
        return ''
    return 'body {\n' + '\n'.join(decls) + '\n}'
