"""Provenance creation, snapshot hashing, and versioned source-cache service."""

import hashlib
import json
from datetime import UTC, datetime, timedelta

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.provenance import ProvenanceRecord, SourceCache
from app.schemas.provenance import ProvenanceCreate


def compute_snapshot_hash(payload: dict | str | bytes) -> str:
    """Compute a deterministic SHA-256 hex digest for an ingested payload."""
    if isinstance(payload, dict):
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    elif isinstance(payload, str):
        raw = payload.encode("utf-8")
    else:
        raw = payload
    return hashlib.sha256(raw).hexdigest()


class ProvenanceService:
    """Manages ProvenanceRecord rows and versioned SourceCache entries."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create_provenance(self, data: ProvenanceCreate) -> ProvenanceRecord:
        """Persist a new ProvenanceRecord."""
        record = ProvenanceRecord(
            source_name=data.source_name,
            source_url_or_doi=data.source_url_or_doi,
            confidence_level=data.confidence_level.value,
            is_user_supplied=data.is_user_supplied,
            license_tag=data.license_tag,
            raw_snapshot_hash=data.raw_snapshot_hash,
            parser_version=data.parser_version,
            notes=data.notes,
        )
        self.db.add(record)
        await self.db.flush()
        return record

    async def get_cached_payload(self, source_name: str, query_key: str) -> SourceCache | None:
        """Return the latest valid, non-expired SourceCache entry if present."""
        stmt = (
            select(SourceCache)
            .where(
                SourceCache.source_name == source_name,
                SourceCache.query_key == query_key,
                SourceCache.status == "valid",
            )
            .order_by(desc(SourceCache.version))
            .limit(1)
        )
        result = await self.db.execute(stmt)
        entry = result.scalar_one_or_none()
        if entry is None:
            return None
        if entry.expires_at is not None:
            expires_at = entry.expires_at
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=UTC)
            if expires_at < datetime.now(UTC):
                return None
        return entry

    async def store_cached_payload(
        self,
        source_name: str,
        query_key: str,
        payload: dict,
        etag: str | None = None,
        ttl_seconds: int | None = None,
    ) -> SourceCache:
        """Store a new versioned snapshot in SourceCache."""
        stmt = (
            select(SourceCache.version)
            .where(SourceCache.source_name == source_name, SourceCache.query_key == query_key)
            .order_by(desc(SourceCache.version))
            .limit(1)
        )
        res = await self.db.execute(stmt)
        latest_ver = res.scalar_one_or_none() or 0

        ttl = ttl_seconds if ttl_seconds is not None else settings.source_cache_ttl_seconds
        expires_at = datetime.now(UTC) + timedelta(seconds=ttl) if ttl > 0 else None

        entry = SourceCache(
            source_name=source_name,
            query_key=query_key,
            payload_json=payload,
            etag=etag,
            version=latest_ver + 1,
            expires_at=expires_at,
            status="valid",
        )
        self.db.add(entry)
        await self.db.flush()
        return entry
