"""Crossref and NCBI PubMed literature provenance connectors."""

from app.core.config import settings
from app.ingestion.base import BaseAPIConnector


class CrossrefConnector(BaseAPIConnector):
    """Queries Crossref REST API (CC0 metadata) for DOI-backed citations."""

    source_name = "Crossref"
    license_tag = "CC0 Metadata"
    requests_per_second = 10.0

    BASE_URL = "https://api.crossref.org/works"

    async def search_works(self, query: str, rows: int = 5) -> list[dict]:
        """Search peer-reviewed works and return DOI, title, journal, and year."""
        params = {"query": query.strip(), "rows": rows, "mailto": settings.crossref_mailto}
        payload, _ = await self._get_json(
            self.BASE_URL,
            query_key=f"works:{query.strip().lower()}:{rows}",
            params=params,
        )
        items = payload.get("message", {}).get("items", [])
        results = []
        for item in items:
            titles = item.get("title") or []
            doi = item.get("DOI")
            results.append(
                {
                    "doi": doi,
                    "url": f"https://doi.org/{doi}" if doi else item.get("URL"),
                    "title": titles[0] if titles else None,
                    "publisher": item.get("publisher"),
                    "type": item.get("type"),
                }
            )
        return results


class PubMedConnector(BaseAPIConnector):
    """Queries NCBI PubMed E-utilities (Public Domain, 3 req/s or 10 req/s with key)."""

    source_name = "PubMed"
    license_tag = "Public Domain (NIH/NLM)"
    requests_per_second = 8.0 if settings.ncbi_api_key else 2.5

    ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
    ESUMMARY_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"

    async def search_articles(self, query: str, retmax: int = 5) -> list[dict]:
        """Search PubMed and return PMIDs with titles and URLs."""
        params: dict[str, str | int] = {
            "db": "pubmed",
            "term": query.strip(),
            "retmode": "json",
            "retmax": retmax,
        }
        if settings.ncbi_api_key:
            params["api_key"] = settings.ncbi_api_key

        search_payload, _ = await self._get_json(
            self.ESEARCH_URL,
            query_key=f"esearch:{query.strip().lower()}:{retmax}",
            params=params,
        )
        pmids = search_payload.get("esearchresult", {}).get("idlist", [])
        if not pmids:
            return []

        sum_params: dict[str, str] = {"db": "pubmed", "id": ",".join(pmids), "retmode": "json"}
        if settings.ncbi_api_key:
            sum_params["api_key"] = settings.ncbi_api_key

        sum_payload, _ = await self._get_json(
            self.ESUMMARY_URL,
            query_key=f"esummary:{','.join(pmids)}",
            params=sum_params,
        )
        result_map = sum_payload.get("result", {})
        articles = []
        for pmid in pmids:
            meta = result_map.get(pmid, {})
            if isinstance(meta, dict):
                articles.append(
                    {
                        "pmid": pmid,
                        "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                        "title": meta.get("title"),
                        "source": meta.get("source"),
                        "pubdate": meta.get("pubdate"),
                    }
                )
        return articles
