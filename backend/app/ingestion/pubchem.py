"""PubChem PUG-REST connector (Public Domain, max 5 req/s)."""

from urllib.parse import quote

from app.ingestion.base import BaseAPIConnector, IngestedIngredientData, IngestedProperty
from app.models.enums import ConfidenceLevel


class PubChemConnector(BaseAPIConnector):
    """Fetches authoritative physicochemical descriptors from NIH/NLM PubChem."""

    source_name = "PubChem"
    license_tag = "Public Domain (NIH/NLM)"
    requests_per_second = 4.5  # Stay safely under 5 req/s limit

    BASE_URL = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"

    async def fetch_by_name(self, name: str) -> IngestedIngredientData | None:
        """Query PubChem PUG-REST by compound/INCI name."""
        encoded = quote(name.strip())
        props = "MolecularFormula,MolecularWeight,XLogP,CanonicalSMILES,TPSA,HBondDonorCount,HBondAcceptorCount"
        url = f"{self.BASE_URL}/compound/name/{encoded}/property/{props}/JSON"
        query_key = f"name:{name.strip().lower()}"

        payload, snap_hash = await self._get_json(url, query_key=query_key)
        table = payload.get("PropertyTable", {}).get("Properties", [])
        if not table:
            return None

        row = table[0]
        cid = row.get("CID")
        source_url = f"https://pubchem.ncbi.nlm.nih.gov/compound/{cid}" if cid else url

        extracted: list[IngestedProperty] = []
        mapping = [
            ("molecular_weight", "MolecularWeight", "g/mol"),
            ("logp", "XLogP", None),
            ("tpsa", "TPSA", "A^2"),
            ("hbd_count", "HBondDonorCount", None),
            ("hba_count", "HBondAcceptorCount", None),
        ]
        for prop_key, api_key, unit in mapping:
            val = row.get(api_key)
            if val is not None:
                try:
                    extracted.append(
                        IngestedProperty(property_key=prop_key, value_numeric=float(val), unit=unit)
                    )
                except (TypeError, ValueError):
                    pass

        return IngestedIngredientData(
            source_name=self.source_name,
            source_url_or_doi=source_url,
            license_tag=self.license_tag,
            confidence_level=ConfidenceLevel.HIGH,
            raw_snapshot_hash=snap_hash,
            pubchem_cid=int(cid) if cid is not None else None,
            smiles=row.get("CanonicalSMILES") or row.get("ConnectivitySMILES"),
            molecular_formula=row.get("MolecularFormula"),
            properties=extracted,
        )
