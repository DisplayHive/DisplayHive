"""The Pretalx plugin's table: the display texts and times.

The table was created in the core by older versions of DisplayHive (their migrations are in the core's history)
and keeps its name; the plugin adopts it (``adopts_tables`` in plugin.json). The API addresses are not here any
more: they are API sources of the core (application/models/apisource.py). The class is built once per process
(see application/plugins/orm.py).
"""

from types import SimpleNamespace
from typing import Optional

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from application.plugins import orm

KEY = 'displayhive.pretalx'


def _build(db):
    class PretalxSettings(db.Model):
        """Single-row table for Pretalx-wide settings."""
        __tablename__ = 'pretalx_settings'
        id: Mapped[int] = mapped_column(primary_key=True)
        time_format: Mapped[str] = mapped_column(String(50), nullable=False, default='HH:mm')
        end_of_day: Mapped[str] = mapped_column(String(5), nullable=False, default='23:59')
        no_session_text: Mapped[str] = mapped_column(String(500), nullable=False, default='No session running')
        coming_up_text: Mapped[str] = mapped_column(String(500), nullable=False, default='Coming up next')
        invalid_data_text: Mapped[str] = mapped_column(String(500), nullable=False, default='Invalid API data')
        sim_datetime: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)

    return SimpleNamespace(PretalxSettings=PretalxSettings)


def load_models():
    """``PretalxSettings`` (the same class every time)."""
    return orm.once(KEY, _build)
