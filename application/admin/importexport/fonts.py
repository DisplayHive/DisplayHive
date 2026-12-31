"""Import/export of uploaded custom fonts, with the font file as part of the deal.

A Font row in db.json is only half of a font: the bytes live in the ZIP's
``fonts/`` folder under the row's exported ``filename``. On import the archive
is user-controlled, so nothing about it is trusted:

* only rows in the resolved selection whose name is valid and whose family
  name does not collide (case-insensitively) with another local or newly
  imported font are considered;
* a row skipped by merge conflict resolution is never written, and never
  replaces an existing file;
* the referenced archive member must exist and pass
  :func:`application.utils.fonts.validate_font_upload` (allowed extension,
  10 MB limit, magic bytes matching the extension); anything else is skipped;
* accepted files are written under a **fresh, unique, server-generated**
  filename in DATA_DIR/fonts, and the row's ``filename`` is set to that same
  name — so a crafted export can neither choose a stored path, overwrite an
  existing file, nor leave the row pointing at a name other than the file
  written (which would 404, or with duplicates make /fonts/<file> ambiguous);
* all validation/selection happens first, and files are written only for the
  accepted rows (exclusive create, never overwrite). Newly written files are
  removed if the database import fails; a file replaced by a merge-overwrite
  is removed only after the commit succeeded.
"""

import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone

from application.core.timeutil import utcnow_naive
from application.utils.fonts import (
    MAX_FONT_SIZE,
    build_stored_font_filename,
    clean_original_filename,
    normalize_font_name,
    sanitize_imported_font_filename,
    validate_font_upload,
)

from .rows import conflict_action

logger = logging.getLogger(__name__)

# The process umask, read once at import (reading it means setting it).
_UMASK = os.umask(0)
os.umask(_UMASK)


@dataclass
class PlannedFont:
    row_id: int
    uuid: str
    name: str
    filename: str
    original_filename: str | None
    format: str
    file_size: int
    created_at: datetime
    data: bytes
    existing_id: int | None = None
    old_filename: str | None = None


@dataclass
class FontImportPlan:
    fonts: list = field(default_factory=list)
    skipped: list = field(default_factory=list)
    written_paths: list = field(default_factory=list)
    old_filenames: list = field(default_factory=list)


def _parse_created_at(raw) -> datetime:
    """Naive UTC datetime from an exported ISO string (falls back to now)."""
    if isinstance(raw, str) and raw:
        try:
            parsed = datetime.fromisoformat(raw)
        except ValueError:
            return utcnow_naive()
        if parsed.tzinfo is not None:
            parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
        return parsed
    return utcnow_naive()


def _skip(plan: FontImportPlan, row, reason: str) -> None:
    filename = row.get('filename') if isinstance(row, dict) else ''
    name = row.get('name') if isinstance(row, dict) else ''
    logger.warning('font import skipped: filename=%r name=%r (%s)', filename, name, reason)
    plan.skipped.append({
        'filename': str(filename or '')[:200],
        'name': str(name or '')[:100],
        'reason': reason,
    })


def _taken_filenames(db, fonts_folder: str) -> set:
    from application.models import Font

    taken = {
        f.filename for f in db.session.execute(db.select(Font)).scalars().all() if f.filename
    }
    if fonts_folder and os.path.isdir(fonts_folder):
        try:
            taken.update(os.listdir(fonts_folder))
        except OSError:
            pass
    return taken


def plan_font_import(ctx, font_archive, fonts_folder) -> FontImportPlan:
    """Validate the selected font rows against the archive without writing anything."""
    from application.models import Font

    plan = FontImportPlan()
    if font_archive is None or not fonts_folder:
        reason = 'font files are only included in ZIP exports' if font_archive is None else 'fonts folder is not configured'
        for row in ctx.rows('fonts'):
            _skip(plan, row, reason)
        return plan

    db = ctx.db
    # A reset import wipes every existing row first, so local names must not
    # block imported fonts (restoring an export onto the instance it came from
    # is the normal case). Only merge can conflict with local rows.
    if ctx.mode == 'merge':
        existing_rows = db.session.execute(db.select(Font)).scalars().all()
        existing_by_uuid = {f.uuid: f for f in existing_rows}
        existing_by_name: dict = {}
        for f in existing_rows:
            if f.name:
                existing_by_name.setdefault(f.name.lower(), set()).add(f.uuid)
    else:
        existing_by_uuid = {}
        existing_by_name = {}
    taken_filenames = _taken_filenames(db, fonts_folder)
    archive_names = set(font_archive.namelist())
    accepted_names: set = set()

    for row in ctx.rows('fonts'):
        if not isinstance(row, dict):
            continue
        row_id = row.get('id')
        row_uuid = row.get('uuid')
        if not isinstance(row_uuid, str) or not row_uuid:
            _skip(plan, row, 'missing uuid')
            continue

        existing = existing_by_uuid.get(row_uuid) if ctx.mode == 'merge' else None
        if existing is not None and conflict_action(ctx.conflict_resolution, row_uuid) != 'overwrite':
            # Skipped merge conflict: no file is written or replaced and the local row stays.
            continue

        safe_name, _ext_format = sanitize_imported_font_filename(row.get('filename'))
        if not safe_name:
            _skip(plan, row, 'invalid or unsupported filename')
            continue
        arcname = f'fonts/{safe_name}'
        if arcname not in archive_names:
            _skip(plan, row, 'file missing from archive')
            continue
        try:
            with font_archive.open(arcname) as member:
                data = member.read(MAX_FONT_SIZE + 1)
        except Exception:
            _skip(plan, row, 'file could not be read from archive')
            continue

        fmt, error = validate_font_upload(safe_name, data)
        if error:
            _skip(plan, row, error)
            continue

        name, name_error = normalize_font_name(row.get('name'))
        if name_error:
            _skip(plan, row, name_error)
            continue

        name_key = name.lower()
        conflicting = existing_by_name.get(name_key, set()) - ({existing.uuid} if existing else set())
        if conflicting or name_key in accepted_names:
            _skip(plan, row, f'a font named "{name}" already exists')
            continue

        original_raw = row.get('original_filename')
        original_filename = clean_original_filename(original_raw) if original_raw else None
        stored_filename = build_stored_font_filename(name, fmt, taken_filenames)
        accepted_names.add(name_key)
        old_filename = None
        if existing is not None and existing.filename and existing.filename != stored_filename:
            old_filename = existing.filename
        plan.fonts.append(PlannedFont(
            row_id=row_id,
            uuid=row_uuid,
            name=name,
            filename=stored_filename,
            original_filename=original_filename,
            format=fmt,
            file_size=len(data),
            created_at=_parse_created_at(row.get('created_at')),
            data=data,
            existing_id=existing.id if existing is not None else None,
            old_filename=old_filename,
        ))

    return plan


def write_planned_font_files(plan: FontImportPlan, fonts_folder: str) -> None:
    """Write the accepted font files (exclusive create, never overwriting)."""
    if not plan.fonts or not fonts_folder:
        return
    os.makedirs(fonts_folder, exist_ok=True)
    root = os.path.realpath(fonts_folder)
    try:
        for item in plan.fonts:
            target = os.path.realpath(os.path.join(fonts_folder, item.filename))
            if os.path.dirname(target) != root:
                raise RuntimeError('Refusing to write a font outside the fonts folder')
            fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                with os.fdopen(fd, 'wb') as handle:
                    handle.write(item.data)
                os.chmod(target, 0o666 & ~_UMASK)
            except Exception:
                try:
                    os.remove(target)
                except OSError:
                    pass
                raise
            plan.written_paths.append(target)
    except Exception:
        cleanup_written_font_files(plan)
        raise


def cleanup_written_font_files(plan: FontImportPlan) -> None:
    """Remove files written for an import that did not commit (best effort)."""
    for path in plan.written_paths:
        try:
            if os.path.isfile(path):
                os.remove(path)
        except OSError:
            logger.warning('Could not remove partially imported font file %s', path, exc_info=True)
    plan.written_paths = []


def remove_replaced_font_files(plan: FontImportPlan, fonts_folder: str) -> None:
    """Delete the old file of a merge-overwritten font after the commit succeeded."""
    if not plan.old_filenames or not fonts_folder:
        return
    root = os.path.realpath(fonts_folder)
    new_names = {item.filename for item in plan.fonts}
    for old_name in plan.old_filenames:
        if not old_name or old_name in new_names:
            continue
        target = os.path.realpath(os.path.join(root, old_name))
        if os.path.dirname(target) != root:
            continue
        try:
            if os.path.isfile(target):
                os.remove(target)
        except OSError:
            logger.warning('Could not remove replaced font file %s', target, exc_info=True)


def import_fonts(ctx, plan: FontImportPlan) -> None:
    """Insert/overwrite the Font rows accepted in *plan* (inside the import transaction)."""
    from application.models import Font

    db = ctx.db
    for item in plan.fonts:
        action = 'inserted'
        obj = db.session.get(Font, item.existing_id) if item.existing_id is not None else None
        if obj is not None:
            action = 'overwritten'
            obj.name = item.name
            obj.filename = item.filename
            obj.original_filename = item.original_filename
            obj.format = item.format
            obj.file_size = item.file_size
            obj.created_at = item.created_at
        else:
            extra = {'id': item.row_id} if ctx.mode == 'reset' else {}
            obj = Font(
                uuid=item.uuid, **extra,
                name=item.name,
                filename=item.filename,
                original_filename=item.original_filename,
                format=item.format,
                file_size=item.file_size,
                created_at=item.created_at,
            )
            db.session.add(obj)
        db.session.flush()
        ctx.id_map['fonts'][item.row_id] = obj.id
        ctx.action['fonts'][item.row_id] = action
        if item.old_filename:
            plan.old_filenames.append(item.old_filename)
    db.session.flush()
