"""Polite, rate-limited, cache-backed INCIDecoder reference connector."""

import re
from html import unescape

import httpx

from app.ingestion.base import RateLimiter
from app.services.provenance_service import ProvenanceService, compute_snapshot_hash


def _slugify_inci(inci_name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", inci_name.strip().lower()).strip("-")
    return slug


class INCIDecoderConnector:
    """Fetches public ingredient function, irritancy, and summary from INCIDecoder with attribution."""

    source_name = "INCIDecoder"
    license_tag = "INCIDecoder Public Reference (Attribution)"
    BASE_URL = "https://incidecoder.com/ingredients"

    def __init__(
        self,
        provenance_svc: ProvenanceService | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.provenance_svc = provenance_svc
        self._external_client = client
        self._limiter = RateLimiter(1.0)  # Polite 1 req/s

    async def fetch_by_inci(self, inci_name: str) -> dict | None:
        """Fetch ingredient page from INCIDecoder; returns None if not found or unavailable."""
        slug = _slugify_inci(inci_name)
        if not slug:
            return None
        url = f"{self.BASE_URL}/{slug}"
        query_key = f"inci:{slug}"

        if self.provenance_svc is not None:
            cached = await self.provenance_svc.get_cached_payload(self.source_name, query_key)
            if cached is not None:
                return cached.payload_json

        await self._limiter.acquire()
        headers = {"User-Agent": "FormulaLab/0.1 (Cosmetic Formulation Research; polite-fetch)"}
        try:
            if self._external_client is not None:
                resp = await self._external_client.get(url, headers=headers, timeout=15.0, follow_redirects=True)
            else:
                async with httpx.AsyncClient() as client:
                    resp = await client.get(url, headers=headers, timeout=15.0, follow_redirects=True)
            if resp.status_code != 200:
                return None
            html = resp.text
        except httpx.HTTPError:
            return None

        # Extract What-it-does / functions & irritancy/comedogenicity ratings if present
        title_match = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.IGNORECASE | re.DOTALL)
        title = unescape(re.sub(r"<[^>]+>", "", title_match.group(1))).strip() if title_match else inci_name

        func_matches = re.findall(
            r'href="/ingredient-functions/[^"]+">([^<]+)</a>', html, re.IGNORECASE
        )
        functions = sorted({unescape(f.strip()) for f in func_matches if f.strip()})

        irr_match = re.search(r"Irritancy:\s*<[^>]*>([^<]+)<", html, re.IGNORECASE)
        com_match = re.search(r"Comedogenicity:\s*<[^>]*>([^<]+)<", html, re.IGNORECASE)

        payload = {
            "source_name": self.source_name,
            "source_url_or_doi": str(resp.url) if hasattr(resp, "url") else url,
            "license_tag": self.license_tag,
            "title": title,
            "functions": functions,
            "irritancy": unescape(irr_match.group(1).strip()) if irr_match else "UNKNOWN",
            "comedogenicity": unescape(com_match.group(1).strip()) if com_match else "UNKNOWN",
            "raw_snapshot_hash": compute_snapshot_hash(html[:4000]),
        }

        if self.provenance_svc is not None:
            await self.provenance_svc.store_cached_payload(
                source_name=self.source_name,
                query_key=query_key,
                payload=payload,
            )
        return payload
