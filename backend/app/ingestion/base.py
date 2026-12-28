"""Base rate-limited HTTP connector with versioned SourceCache integration."""

import asyncio
import time
from dataclasses import dataclass, field

import httpx

from app.models.enums import ConfidenceLevel
from app.services.provenance_service import ProvenanceService, compute_snapshot_hash


@dataclass
class IngestedProperty:
    """Normalized property extracted from an authoritative source."""

    property_key: str
    value_numeric: float | None = None
    value_text: str | None = None
    unit: str | None = None
    condition_notes: str | None = None


@dataclass
class IngestedIngredientData:
    """Normalized result from an external API or curated dataset."""

    source_name: str
    source_url_or_doi: str
    license_tag: str
    confidence_level: ConfidenceLevel
    raw_snapshot_hash: str
    pubchem_cid: int | None = None
    cas_number: str | None = None
    smiles: str | None = None
    molecular_formula: str | None = None
    properties: list[IngestedProperty] = field(default_factory=list)
    citations: list[dict] = field(default_factory=list)


class RateLimiter:
    """Simple async minimum-interval rate limiter."""

    def __init__(self, requests_per_second: float) -> None:
        self._min_interval = 1.0 / max(requests_per_second, 0.1)
        self._last_call = 0.0
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        async with self._lock:
            now = time.monotonic()
            wait = self._min_interval - (now - self._last_call)
            if wait > 0:
                await asyncio.sleep(wait)
            self._last_call = time.monotonic()


class BaseAPIConnector:
    """Shared HTTP + cache + rate-limit logic for external APIs."""

    source_name: str = ""
    license_tag: str = ""
    requests_per_second: float = 3.0

    def __init__(
        self,
        provenance_svc: ProvenanceService,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.provenance_svc = provenance_svc
        self._external_client = client
        self._limiter = RateLimiter(self.requests_per_second)

    async def _get_json(self, url: str, query_key: str, params: dict | None = None, headers: dict | None = None) -> tuple[dict, str]:
        """Fetch JSON with SourceCache lookup and rate limiting."""
        cached = await self.provenance_svc.get_cached_payload(self.source_name, query_key)
        if cached is not None:
            return cached.payload_json, compute_snapshot_hash(cached.payload_json)

        await self._limiter.acquire()
        if self._external_client is not None:
            resp = await self._external_client.get(url, params=params, headers=headers, timeout=20.0)
            resp.raise_for_status()
            payload = resp.json()
            etag = resp.headers.get("ETag")
        else:
            async with httpx.AsyncClient() as client:
                resp = await client.get(url, params=params, headers=headers, timeout=20.0)
                resp.raise_for_status()
                payload = resp.json()
                etag = resp.headers.get("ETag")

        await self.provenance_svc.store_cached_payload(
            source_name=self.source_name,
            query_key=query_key,
            payload=payload,
            etag=etag,
        )
        return payload, compute_snapshot_hash(payload)
