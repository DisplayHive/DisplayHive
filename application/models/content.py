"""Content-related database models."""

from datetime import datetime
from typing import Optional
from uuid import uuid4
from sqlalchemy import String, Text, Table, Column, Integer, Float, ForeignKey, DateTime, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .base import db, content_element_screengroup
from application.core.timeutil import utcnow_naive

# Many-to-many association table for Layout and ContentContainer
layout_container = Table(
    'layout_container',
    db.Model.metadata,
    Column('layout_id', Integer, ForeignKey('layout.id'), primary_key=True),
    Column('contentcontainer_id', Integer, ForeignKey('contentcontainer.id'), primary_key=True),
)


# Layout variation membership: which containers a variation (a Layout at one
# non-base aspect ratio) contains. The base (16:9) membership stays in
# layout_container above.
layout_variation_container = Table(
    'layout_variation_container',
    db.Model.metadata,
    Column('variation_id', Integer, ForeignKey('layout_variation.id', ondelete='CASCADE'), primary_key=True),
    Column('contentcontainer_id', Integer, ForeignKey('contentcontainer.id', ondelete='CASCADE'), primary_key=True),
)


class ContentElement(db.Model):
    """Content element model for displaying on screens.

    A ContentElement has no direct container reference: its Contenttype
    defines one field (TagConfig) per container it targets, so a single
    ContentElement's field values fan out to every container its
    Contenttype's fields are mapped to.
    """
    __tablename__ = 'content_element'
    id: Mapped[int] = mapped_column(primary_key=True)
    uuid: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False, default=lambda: str(uuid4()))
    active: Mapped[bool]
    title: Mapped[str] = mapped_column(String(255))
    html: Mapped[str] = mapped_column(Text)
    duration: Mapped[int]
    # store serialized POST input
    serialized_input: Mapped[str] = mapped_column(Text)
    # Scheduling: optional start/end datetime for time-limited display
    start_time: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    end_time: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    # Weekly time windows (JSON text, see application/admin/content/recurrence.py); NULL = always.
    recurrence: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # When the row was last written (UTC, naive) — the Dashboard's "recently changed". Rows from
    # before the column existed stay NULL until they are edited.
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime, nullable=True,
        default=utcnow_naive,
        onupdate=utcnow_naive,
    )
    # Foreign key to Contenttype
    contenttype_id: Mapped[int] = mapped_column(db.Integer, db.ForeignKey('contenttype.id'), nullable=True, index=True)
    # Relationship to Contenttype
    contenttype: Mapped["Contenttype"] = relationship("Contenttype", back_populates="content_elements")
    # many-to-many: a ContentElement can be assigned to many Screengroups
    screengroups: Mapped[list["Screengroup"]] = relationship("Screengroup", secondary="content_element_screengroup", back_populates="content_elements")


class Design(db.Model):
    """Design model: global screen skin (HTML/CSS). Exactly one is active instance-wide."""
    __tablename__ = 'design'
    id: Mapped[int] = mapped_column(primary_key=True)
    uuid: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False, default=lambda: str(uuid4()))
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, nullable=True)
    html: Mapped[str] = mapped_column(Text)
    css: Mapped[str] = mapped_column(Text, nullable=True)
    isDefault: Mapped[bool] = mapped_column(db.Boolean, default=False, nullable=False)
    # Backdrop: plain body background-color, plus an image URL rendered as
    # the bottommost `background-image` layer, beneath any Gradients.
    background_color: Mapped[str] = mapped_column(String(64), nullable=True)
    background_image_url: Mapped[str] = mapped_column(Text, nullable=True)
    background_repeat: Mapped[str] = mapped_column(String(20), nullable=True)
    background_size: Mapped[str] = mapped_column(String(30), nullable=True)
    # Percent (0-100, default 100/fully visible). CSS has no native opacity
    # for just a background-image (unlike `opacity` on the element, which
    # would also fade the content containers on top of it), so < 100 is
    # faked with a translucent overlay of background_color (or black)
    # layered directly on top of the image — see render_backdrop_css().
    background_opacity: Mapped[int] = mapped_column(Integer, nullable=True)
    # Animated canvas background effect (beautiful-backgrounds web component),
    # rendered behind the Backdrop/gradients/image by the screen client — not
    # representable as CSS, so unlike the Backdrop it's delivered as data
    # (effect key + settings) rather than assembled into the Design's CSS.
    # `background_effect` is a registry key (e.g. 'star-trail') or null/blank
    # for none; `background_effect_settings` is a JSON object of that
    # effect's own parameters, opaque to the backend — see
    # frontends/screen/ts/screen/background-effects.ts for the registry.
    background_effect: Mapped[str] = mapped_column(String(50), nullable=True)
    background_effect_settings: Mapped[str] = mapped_column(Text, nullable=True)
    # Named color palette scoped to this Design, offered as quick-pick swatches
    # everywhere else in this Design's editor a color is chosen (backdrop,
    # global/per-container font color, gradient stops, effect color params).
    # JSON-encoded list of {"name": ..., "hex": "#rrggbb"} objects, opaque here.
    default_colors: Mapped[str] = mapped_column(Text, nullable=True)
    # JSON list of extra aspect ratios ("W:H") offered for Screens and Layout
    # variations; 16:9 is the always-available base and is not listed here.
    aspect_ratios: Mapped[str] = mapped_column(Text, nullable=True)
    # Progress indicator: a thin bar along the bottom of the screen that fills
    # over the time the current content is shown. Colour is a literal or an
    # "@default:<id>" palette reference; height in vh; direction 'ltr'|'rtl'.
    indicator_enabled: Mapped[bool] = mapped_column(db.Boolean, default=False, nullable=False, server_default=db.false())
    indicator_color: Mapped[str] = mapped_column(String(64), nullable=True)
    indicator_height: Mapped[float] = mapped_column(Float, nullable=True)
    indicator_direction: Mapped[str] = mapped_column(String(8), nullable=True)
    # Transition between the contents of a container when the next scene replaces it (see
    # frontends/screen/ts/screen/transitions.ts). `transition` is a type ('fade', 'slide', …; NULL = none),
    # `transition_direction` the direction for the types that have one, `transition_duration_ms` how long it takes.
    transition: Mapped[str] = mapped_column(String(20), nullable=True)
    transition_direction: Mapped[str] = mapped_column(String(8), nullable=True)
    transition_duration_ms: Mapped[int] = mapped_column(Integer, nullable=True)
    # True: the new content comes in only after the old has left, each taking half of the duration.
    transition_sequential: Mapped[bool] = mapped_column(db.Boolean, default=False, nullable=False, server_default=db.false())
    # True: containers whose content stays the same at a scene change are animated too (out and in again).
    # 'container' (each container on its own) or 'slide' (one effect across the whole screen); NULL = container.
    transition_scope: Mapped[str] = mapped_column(String(10), nullable=True)
    # Containers start one after another instead of all at once: 'order', 'top-bottom', 'left-right', 'centre-out', 'random'.
    transition_stagger: Mapped[str] = mapped_column(String(12), nullable=True)
    transition_unchanged: Mapped[bool] = mapped_column(db.Boolean, default=False, nullable=False, server_default=db.false())
    # Ordered, many-to-many: a Design can stack several Gradients as layered
    # `background-image` values (CSS supports comma-separated layers) —
    # see DesignGradient.order and application/admin/designs/helper.py.
    design_gradients: Mapped[list["DesignGradient"]] = relationship(
        "DesignGradient", back_populates="design", order_by="DesignGradient.order",
        cascade="all, delete-orphan",
    )


class Gradient(db.Model):
    """A reusable, named CSS gradient, applied as one layer of a Design's
    body background — reusable across Designs, edited via its own dialog on
    the Design page. Covers the three widely-supported CSS gradient
    functions (linear/radial/conic) and their `repeating-` variants.

    `stops` is a JSON-encoded list of ``{"color": "#rrggbb", "position": 0-100}``
    objects (at least two, ordered by position) — kept as one field rather
    than a child table since a gradient's stops are always edited/read as a
    whole, never queried individually.

    `angle` means different things per type: the direction for linear, the
    starting angle (`from <angle>`) for conic, and is unused for radial.
    `shape`/`size` are radial-only (e.g. 'circle'/'closest-side' — CSS
    keywords, blank means the CSS default). `position_x`/`position_y` (0-100,
    i.e. percent) place the `at <x> <y>` origin for radial/conic gradients.
    """
    __tablename__ = 'gradient'
    id: Mapped[int] = mapped_column(primary_key=True)
    uuid: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False, default=lambda: str(uuid4()))
    name: Mapped[str] = mapped_column(String(255))
    type: Mapped[str] = mapped_column(String(20), default='linear', nullable=False)  # 'linear' | 'radial' | 'conic'
    repeating: Mapped[bool] = mapped_column(db.Boolean, default=False, nullable=False)
    angle: Mapped[int] = mapped_column(Integer, default=180, nullable=False)  # degrees; linear direction / conic start
    shape: Mapped[str] = mapped_column(String(20), nullable=True)  # 'circle' | 'ellipse' (radial only)
    size: Mapped[str] = mapped_column(String(30), nullable=True)  # e.g. 'closest-side' (radial only)
    position_x: Mapped[float] = mapped_column(Float, default=50.0, nullable=False)  # percent; radial/conic
    position_y: Mapped[float] = mapped_column(Float, default=50.0, nullable=False)  # percent; radial/conic
    stops: Mapped[str] = mapped_column(Text, default='[]', nullable=False)


class DesignGradient(db.Model):
    """Ordered association between a Design and one Gradient it applies.

    `order` controls background-image stacking order (lower = listed first,
    i.e. the frontmost layer — later/higher layers only show through where
    an earlier layer's stops are transparent).
    """
    __tablename__ = 'design_gradient'
    __table_args__ = (
        UniqueConstraint('design_id', 'gradient_id', name='uq_design_gradient'),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    design_id: Mapped[int] = mapped_column(Integer, ForeignKey('design.id'), nullable=False)
    gradient_id: Mapped[int] = mapped_column(Integer, ForeignKey('gradient.id'), nullable=False)
    order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    design: Mapped["Design"] = relationship("Design", back_populates="design_gradients")
    gradient: Mapped["Gradient"] = relationship("Gradient")


class Layout(db.Model):
    """A named, reusable group of positioned ContentContainers.

    Purely an admin-side organizational concept: it groups containers and
    scopes which containers a Contenttype's handlers may target. It has no
    runtime "screen uses this Layout" meaning.
    """
    __tablename__ = 'layout'
    id: Mapped[int] = mapped_column(primary_key=True)
    uuid: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False, default=lambda: str(uuid4()))
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, nullable=True)
    # Many-to-many relationship to ContentContainer
    contentcontainers: Mapped[list["ContentContainer"]] = relationship("ContentContainer", secondary=layout_container, back_populates="layouts")
    # Contenttypes scoped to this Layout
    contenttypes: Mapped[list["Contenttype"]] = relationship("Contenttype", back_populates="layout")
    # Per-aspect-ratio variants (the base 16:9 one is `contentcontainers` above)
    variations: Mapped[list["LayoutVariation"]] = relationship("LayoutVariation", back_populates="layout", cascade="all, delete-orphan")


class LayoutVariation(db.Model):
    """A Layout at one non-base aspect ratio: its own set of member containers.

    The base (16:9) variant is the Layout's own `contentcontainers`. Container
    positions per ratio live in ContainerPosition (shared by every Layout that
    uses the container); all other container properties are shared.
    """
    __tablename__ = 'layout_variation'
    __table_args__ = (UniqueConstraint('layout_id', 'aspect_ratio', name='uq_layout_variation'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    layout_id: Mapped[int] = mapped_column(Integer, ForeignKey('layout.id', ondelete='CASCADE'), nullable=False, index=True)
    aspect_ratio: Mapped[str] = mapped_column(String(16), nullable=False)
    layout: Mapped["Layout"] = relationship("Layout", back_populates="variations")
    contentcontainers: Mapped[list["ContentContainer"]] = relationship("ContentContainer", secondary=layout_variation_container)


class ContainerPosition(db.Model):
    """A container's position/size (vh/vw) at one non-base aspect ratio.

    Absent row = the container has no dedicated position at that ratio and
    falls back to its base (16:9) columns.
    """
    __tablename__ = 'container_position'
    __table_args__ = (UniqueConstraint('contentcontainer_id', 'aspect_ratio', name='uq_container_position'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    contentcontainer_id: Mapped[int] = mapped_column(Integer, ForeignKey('contentcontainer.id', ondelete='CASCADE'), nullable=False, index=True)
    aspect_ratio: Mapped[str] = mapped_column(String(16), nullable=False)
    top: Mapped[float] = mapped_column(Float, nullable=False)
    left: Mapped[float] = mapped_column(Float, nullable=False)
    width: Mapped[float] = mapped_column(Float, nullable=False)
    height: Mapped[float] = mapped_column(Float, nullable=False)


class ContentContainer(db.Model):
    """A standalone content container: a screen-relative position (vh/vw) and size,
    rendered as an absolutely-positioned overlay. Reusable across multiple Layouts."""
    __tablename__ = 'contentcontainer'
    id: Mapped[int] = mapped_column(primary_key=True)
    uuid: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False, default=lambda: str(uuid4()))
    name: Mapped[str] = mapped_column(String(255))  # Display/reference name (e.g., 'maincontent', 'sidebar')
    order: Mapped[int] = mapped_column(Integer, default=0)  # Display order in admin lists
    # Position/size on screen, in viewport-relative units.
    top: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)  # vh
    left: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)  # vw
    width: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)  # vw
    height: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)  # vh
    # When true, the Layout editor blocks drag/resize on this container until
    # unlocked again — a shared, persisted property (not per-Layout), since
    # the container itself is the standalone entity being positioned.
    locked: Mapped[bool] = mapped_column(db.Boolean, default=False, nullable=False)
    # When true, the container is sent to screens (and so its Container Design
    # background/border etc. is visible) even when it has no content at all;
    # otherwise an empty container is omitted entirely, as before.
    show_when_empty: Mapped[bool] = mapped_column(db.Boolean, default=False, nullable=False)
    # Fallback content shown when no active scene's field currently targets
    # this container. Reuses the same field_handler transform as TagConfig
    # (textklein, image, pretalx_table, etc); null field_handler means no
    # default is configured and the container just stays blank as before.
    default_field_handler: Mapped[str] = mapped_column(String(50), nullable=True)
    default_content: Mapped[str] = mapped_column(Text, nullable=True)
    # Many-to-many relationship to Layout
    layouts: Mapped[list["Layout"]] = relationship("Layout", secondary=layout_container, back_populates="contentcontainers")
    # TagConfigs (fields) targeting this container
    tagconfigs: Mapped[list["TagConfig"]] = relationship("TagConfig", back_populates="contentcontainer")
    # Dedicated positions at non-base aspect ratios
    positions: Mapped[list["ContainerPosition"]] = relationship("ContainerPosition", cascade="all, delete-orphan")


class DesignContainerStyle(db.Model):
    """One CSS property override for a single container, scoped to one Design.

    A generic (property, value) row rather than a dedicated column per CSS
    property, so new style categories (the "Font" group is the first; more
    can follow later) don't need a schema migration each time. An empty
    value means the property is intentionally left unset — it's skipped
    when generating CSS rather than being rendered as `prop: ;`. Rendered
    into `.dh-container-<id> { ... }` rules and appended to the owning
    Design's CSS — see application/admin/designs/helper.py.
    """
    __tablename__ = 'design_container_style'
    __table_args__ = (
        UniqueConstraint('design_id', 'contentcontainer_id', 'property', name='uq_design_container_style'),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    design_id: Mapped[int] = mapped_column(Integer, ForeignKey('design.id'), nullable=False)
    contentcontainer_id: Mapped[int] = mapped_column(Integer, ForeignKey('contentcontainer.id'), nullable=False)
    property: Mapped[str] = mapped_column(String(100), nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=True)


class DesignGlobalStyle(db.Model):
    """One CSS property override applied to every container, scoped to one
    Design — the "global" counterpart to DesignContainerStyle's per-container
    overrides. Rendered into a single `.dh-container { ... }` rule (every
    container div carries this shared class alongside its own
    `.dh-container-<id>`) — see application/admin/designs/helper.py.

    CSS precedence (all three layers share equal-specificity single-class
    selectors, so source order decides ties): per-container overrides render
    first, global overrides second, and the Design's own hand-written CSS
    last — so a plain CSS edit always wins, global styling wins over a
    per-container tweak, and an unset property just falls through.
    """
    __tablename__ = 'design_global_style'
    __table_args__ = (
        UniqueConstraint('design_id', 'property', name='uq_design_global_style'),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    design_id: Mapped[int] = mapped_column(Integer, ForeignKey('design.id'), nullable=False)
    property: Mapped[str] = mapped_column(String(100), nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=True)


class Contenttype(db.Model):
    """Content type model defining how content is structured.

    Bound to exactly one Layout. Each ContentContainer the Contenttype uses
    is itself one field (TagConfig) with an assigned field_handler — there is
    no separate render template: a field's transformed value directly becomes
    its target container's rendered content.
    """
    id: Mapped[int] = mapped_column(primary_key=True)
    uuid: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False, default=lambda: str(uuid4()))
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, nullable=True)
    layout_id: Mapped[int] = mapped_column(db.Integer, db.ForeignKey('layout.id'), nullable=True)
    layout: Mapped["Layout"] = relationship("Layout", back_populates="contenttypes")
    # Relationship to ContentElement
    content_elements: Mapped[list["ContentElement"]] = relationship("ContentElement", back_populates="contenttype")
    # Relationship to TagConfig (fields; one per container this contenttype uses)
    tagconfigs: Mapped[list["TagConfig"]] = relationship("TagConfig", back_populates="contenttype", cascade="all, delete-orphan")


class TagConfig(db.Model):
    """A field belonging to a Contenttype, targeting one of its containers.

    Reuses the existing field_handler types (textklein, image, pretalx_table,
    etc). The field's transformed value becomes the rendered content of
    contentcontainer_id, which must be one of the containers in the
    Contenttype's Layout.
    """
    __tablename__ = 'tagconfig'
    id: Mapped[int] = mapped_column(primary_key=True)
    contenttype_id: Mapped[int] = mapped_column(db.Integer, db.ForeignKey('contenttype.id'), nullable=True, index=True)
    contentcontainer_id: Mapped[int] = mapped_column(db.Integer, db.ForeignKey('contentcontainer.id'), nullable=True, index=True)
    field_name: Mapped[str] = mapped_column(String(255))  # e.g., 'title', 'text', 'image_url'
    field_handler: Mapped[str] = mapped_column(String(50))   # e.g., 'text', 'textarea', 'number', 'url'
    field_label: Mapped[str] = mapped_column(String(255), nullable=True)  # Display label
    required: Mapped[bool] = mapped_column(db.Boolean, default=False)
    # JSON-serialized dict of this field's preset value(s) — same flat
    # key-shape (field_name plus its handler-specific suffixes, e.g.
    # '<name>__size', '<name>__image_mode') the Content Editor stores per
    # field, scoped to just this one field. Only meaningful for keys flagged
    # in option_flags; see render_content_fields() in admin/content/helper.py.
    default_value: Mapped[str] = mapped_column(Text, nullable=True)
    # JSON-serialized {"<wire-key>": {"locked": bool, "hidden": bool}} — one
    # entry per individual sub-setting the field exposes (e.g. an 'image'
    # field's mode/value/size are each independently lockable/hideable, not
    # the field as a whole). "locked": still shown in the Content Editor,
    # pre-filled from default_value, but disabled. "hidden": doesn't show at
    # all; default_value is always used when rendering.
    option_flags: Mapped[str] = mapped_column(Text, nullable=True)
    order: Mapped[int] = mapped_column(Integer, default=0)  # Display order
    # Relationship to Contenttype
    contenttype: Mapped["Contenttype"] = relationship("Contenttype", back_populates="tagconfigs")
    contentcontainer: Mapped["ContentContainer"] = relationship("ContentContainer", back_populates="tagconfigs")


class SystemSetting(db.Model):
    """Key/value store for system-wide configuration."""
    __tablename__ = 'system_setting'
    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=True)


class AlertSubscription(db.Model):
    """Subscription linking a TelegramUser to a specific alert type."""
    __tablename__ = 'alert_subscription'
    __table_args__ = (
        UniqueConstraint('user_id', 'alert_type', name='uq_alert_subscription_user_type'),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey('telegram_users.id', ondelete='CASCADE'), nullable=False)
    alert_type: Mapped[str] = mapped_column(String(64), nullable=False)


class TelegramUser(db.Model):
    """Saved Telegram users for alert notifications."""
    __tablename__ = 'telegram_users'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    chat_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)


class Media(db.Model):
    """Media model for managing images and videos."""
    __tablename__ = 'media'
    id: Mapped[int] = mapped_column(primary_key=True)
    uuid: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False, default=lambda: str(uuid4()))
    filename: Mapped[str] = mapped_column(String(255))  # Original filename
    title: Mapped[str] = mapped_column(String(255), nullable=True)  # User-defined title
    tags: Mapped[str] = mapped_column(Text, nullable=True)  # Comma-separated tags
    folder_path: Mapped[str] = mapped_column(String(512), default='')  # Path within media folder (e.g., 'category/subcategory')
    mime_type: Mapped[str] = mapped_column(String(100), nullable=True)  # MIME type (image/jpeg, video/mp4, etc.)
    file_size: Mapped[int] = mapped_column(Integer, nullable=True)  # File size in bytes
    created_at: Mapped[datetime] = mapped_column(DateTime)


class Font(db.Model):
    """A user-uploaded webfont usable as a Design's ``font-family``.

    The font file lives under DATA_DIR/fonts (application/core/paths.py) and is
    served by /fonts/<filename> only while a row with that filename exists. The
    filename is server-generated and unique, so row and file always match and a
    file can never be reached just by being on disk. ``name`` is the CSS
    font-family name; uploads and imports keep it unique case-insensitively.
    Each upload is one regular face — browsers synthesise bold/italic from it.
    """
    __tablename__ = 'font'
    id: Mapped[int] = mapped_column(primary_key=True)
    uuid: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False, default=lambda: str(uuid4()))
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)  # server-generated stored filename
    original_filename: Mapped[str] = mapped_column(String(255), nullable=True)
    format: Mapped[str] = mapped_column(String(20), nullable=False)  # CSS format(): truetype/opentype/woff/woff2
    file_size: Mapped[int] = mapped_column(Integer, nullable=True)  # bytes
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow_naive)

