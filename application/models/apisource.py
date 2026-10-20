"""API sources: addresses of JSON APIs that content shows data from (a schedule, the weather, departures …).

A source is one fully specified address with how often to fetch it. ``adapter`` says which API it is (``pretalx``,
``generic``, …); the adapters come from plugins (application/apisources/adapters.py). The server fetches the address
in the background, keeps the last good answer in ``ApiCache`` and renders the content that uses the source again. The
field handlers read the cache and never call the API themselves.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import db


class ApiSource(db.Model):
    """One address of a JSON API, with its polling settings and the state of the last fetches."""
    __tablename__ = 'api_source'

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    #: Which API this is: the id of an adapter (``pretalx``) or ``generic`` for any JSON.
    adapter: Mapped[str] = mapped_column(String(60), nullable=False, default='generic', server_default='generic')
    url: Mapped[str] = mapped_column(Text)
    polling_enabled: Mapped[bool] = mapped_column(db.Boolean, default=False)
    polling_interval: Mapped[int] = mapped_column(Integer, default=300)  # seconds
    last_success: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    last_failure: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    #: Why the last fetch failed (empty after a success).
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_valid: Mapped[Optional[bool]] = mapped_column(db.Boolean, nullable=True)
    cache: Mapped[Optional["ApiCache"]] = relationship(
        "ApiCache", back_populates="source", cascade="all, delete-orphan", uselist=False
    )


class ApiCache(db.Model):
    """The last good answer of an ``ApiSource``."""
    __tablename__ = 'api_cache'

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(Integer, ForeignKey('api_source.id', ondelete='CASCADE'))
    cached_json: Mapped[str] = mapped_column(Text)
    fetched_at: Mapped[datetime] = mapped_column(DateTime)
    source: Mapped["ApiSource"] = relationship("ApiSource", back_populates="cache")
