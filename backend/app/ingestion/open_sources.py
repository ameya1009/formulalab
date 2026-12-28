"""OpenFDA and Open Beauty Facts API connectors."""

from app.core.config import settings
from app.ingestion.base import BaseAPIConnector


class OpenFDAConnector(BaseAPIConnector):
    """Queries US FDA OpenFDA API (Public Domain)."""

    source_name = "OpenFDA"
    license_tag = "Public Domain (US FDA)"
    requests_per_second = 10.0 if settings.openfda_api_key else 3.5

    DRUG_LABEL_URL = "https://api.fda.gov/drug/label.json"

    async def search_otc_monograph_labels(self, active_ingredient: str, limit: int = 5) -> list[dict]:
        """Search OTC monograph drug labels (e.g. sunscreens, anti-acne actives)."""
        params: dict[str, str | int] = {
            "search": f'active_ingredient:"{active_ingredient.strip()}"',
            "limit": limit,
        }
        if settings.openfda_api_key:
            params["api_key"] = settings.openfda_api_key

        payload, _ = await self._get_json(
            self.DRUG_LABEL_URL,
            query_key=f"otc:{active_ingredient.strip().lower()}:{limit}",
            params=params,
        )
        results = []
        for item in payload.get("results", []):
            openfda_meta = item.get("openfda", {})
            results.append(
                {
                    "brand_name": openfda_meta.get("brand_name", []),
                    "active_ingredient": item.get("active_ingredient", []),
                    "warnings": item.get("warnings", []),
                    "url": "https://api.fda.gov/drug/label.json",
                }
            )
        return results


class OpenBeautyFactsConnector(BaseAPIConnector):
    """Queries Open Beauty Facts (ODbL 1.0, max 100 req/min)."""

    source_name = "Open Beauty Facts"
    license_tag = "ODbL 1.0 (Attribution + Share-Alike)"
    requests_per_second = 1.5  # <= 90 req/min

    SEARCH_URL = "https://world.openbeautyfacts.org/cgi/search.pl"

    async def search_products_with_ingredient(self, inci_name: str, page_size: int = 5) -> list[dict]:
        """Find real market products containing an INCI ingredient for usage-context reference."""
        params = {
            "search_terms": inci_name.strip(),
            "search_simple": 1,
            "action": "process",
            "json": 1,
            "page_size": page_size,
        }
        headers = {"User-Agent": "FormulaLab/0.1 (research@formulalab.local)"}
        payload, _ = await self._get_json(
            self.SEARCH_URL,
            query_key=f"obf:{inci_name.strip().lower()}:{page_size}",
            params=params,
            headers=headers,
        )
        products = []
        for prod in payload.get("products", []):
            products.append(
                {
                    "code": prod.get("code"),
                    "product_name": prod.get("product_name"),
                    "brands": prod.get("brands"),
                    "ingredients_text": prod.get("ingredients_text"),
                    "url": f"https://world.openbeautyfacts.org/product/{prod.get('code')}"
                    if prod.get("code")
                    else "https://world.openbeautyfacts.org/",
                }
            )
        return products
