"""Provenance and versioned source-cache ORM models."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, Index, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, JSONType


def utc_now() -> datetime:
    return datetime.now(UTC)


class ProvenanceRecord(Base):
    """Authoritative source metadata attached to every stored fact."""

    __tablename__ = "provenance_records"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    source_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    source_url_or_doi: Mapped[str] = mapped_column(Text, nullable=False)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    confidence_level: Mapped[str] = mapped_column(String(32), nullable=False)
    is_user_supplied: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    license_tag: Mapped[str | None] = mapped_column(String(120), nullable=True)
    raw_snapshot_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    parser_version: Mapped[str] = mapped_column(String(32), default="1.0.0", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class SourceCache(Base):
    """Versioned cache for external API responses and bulk source snapshots."""

    __tablename__ = "source_cache"
    __table_args__ = (
        Index("ix_source_cache_lookup", "source_name", "query_key", "version"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    source_name: Mapped[str] = mapped_column(String(120), nullable=False)
    query_key: Mapped[str] = mapped_column(String(512), nullable=False)
    payload_json: Mapped[dict] = mapped_column(JSONType, nullable=False)
    etag: Mapped[str | None] = mapped_column(String(256), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="valid", nullable=False)
