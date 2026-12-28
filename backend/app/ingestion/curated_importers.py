"""Structured curated importers for non-API / licensed regulatory & safety sources.

Covers:
- EU CosIng CSV exports (Commission Decision 2011/833/EU)
- CIR & SCCS safety assessment summaries (structured JSON/CSV with URL/DOI)
- IFRA Standards (structured compliance table)
- India Cosmetics Rules 2020 & BIS IS 4707 (structured regulatory table)
"""

import csv
import io
from dataclasses import dataclass

from app.models.enums import ConfidenceLevel, RegulatoryRegion, RegulatoryStatus
from app.schemas.ingredient import IngredientCreate, IngredientPropertyCreate, RegulatoryRuleCreate
from app.schemas.provenance import ProvenanceCreate
from app.services.ingredient_service import IngredientService
from app.services.provenance_service import compute_snapshot_hash


@dataclass
class CuratedImportResult:
    """Counts of imported records from a structured authoritative file."""

    source_name: str
    ingredients_processed: int
    rules_added: int
    properties_added: int


async def import_cosing_csv(
    ingredient_svc: IngredientService,
    csv_bytes: bytes,
    source_url: str = "https://ec.europa.eu/growth/tools-databases/cosing/",
) -> CuratedImportResult:
    """Import an official EU CosIng CSV export with Commission Decision 2011/833/EU provenance."""
    text = csv_bytes.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    snap_hash = compute_snapshot_hash(csv_bytes)

    ing_count = 0
    rule_count = 0
    prop_count = 0

    for row in reader:
        norm = {k.strip().lower(): (v.strip() if v else "") for k, v in row.items() if k}
        inci = norm.get("inci name") or norm.get("inci_name")
        if not inci:
            continue

        ing = await ingredient_svc.find_by_inci(inci)
        if ing is None:
            ing = await ingredient_svc.create_ingredient(
                IngredientCreate(
                    inci_name=inci,
                    cas_number=norm.get("cas no") or norm.get("cas_number") or None,
                    ec_number=norm.get("ec no") or norm.get("ec_number") or None,
                    is_user_supplied=False,
                )
            )
        ing_count += 1

        func_text = norm.get("function") or norm.get("functions")
        if func_text:
            await ingredient_svc.add_property(
                ing.id,
                IngredientPropertyCreate(
                    property_key="cosing_functions",
                    value_text=func_text,
                    is_user_supplied=False,
                    provenance=ProvenanceCreate(
                        source_name="EU CosIng",
                        source_url_or_doi=source_url,
                        confidence_level=ConfidenceLevel.HIGH,
                        is_user_supplied=False,
                        license_tag="Commission Decision 2011/833/EU",
                        raw_snapshot_hash=snap_hash,
                    ),
                ),
            )
            prop_count += 1

        restriction = norm.get("restriction") or norm.get("sccs_annex")
        if restriction:
            status = RegulatoryStatus.RESTRICTED
            if "prohibited" in restriction.lower() or "annex ii" in restriction.lower():
                status = RegulatoryStatus.BANNED
            await ingredient_svc.add_regulatory_rule(
                ing.id,
                RegulatoryRuleCreate(
                    region=RegulatoryRegion.EU,
                    status=status,
                    conditions_text=restriction,
                    is_user_supplied=False,
                    provenance=ProvenanceCreate(
                        source_name="EU CosIng",
                        source_url_or_doi=source_url,
                        confidence_level=ConfidenceLevel.HIGH,
                        is_user_supplied=False,
                        license_tag="Commission Decision 2011/833/EU",
                        raw_snapshot_hash=snap_hash,
                    ),
                ),
            )
            rule_count += 1

    return CuratedImportResult(
        source_name="EU CosIng",
        ingredients_processed=ing_count,
        rules_added=rule_count,
        properties_added=prop_count,
    )


async def import_regulatory_rules_json(
    ingredient_svc: IngredientService,
    records: list[dict],
    source_name: str,
    license_tag: str,
    default_region: RegulatoryRegion,
) -> CuratedImportResult:
    """Import structured regulatory/safety rules (CIR, SCCS, IFRA, India Rules 2020/BIS IS 4707)."""
    snap_hash = compute_snapshot_hash({"source": source_name, "count": len(records)})
    ing_count = 0
    rule_count = 0

    for item in records:
        inci = str(item.get("inci_name", "")).strip()
        if not inci:
            continue
        ing = await ingredient_svc.find_by_inci(inci)
        if ing is None:
            ing = await ingredient_svc.create_ingredient(
                IngredientCreate(
                    inci_name=inci,
                    cas_number=item.get("cas_number"),
                    is_user_supplied=False,
                )
            )
        ing_count += 1

        region = RegulatoryRegion(item.get("region", default_region.value))
        status = RegulatoryStatus(item.get("status", RegulatoryStatus.RESTRICTED.value))
        await ingredient_svc.add_regulatory_rule(
            ing.id,
            RegulatoryRuleCreate(
                region=region,
                status=status,
                max_conc_pct=item.get("max_conc_pct"),
                product_scope=item.get("product_scope"),
                conditions_text=item.get("conditions_text"),
                is_user_supplied=False,
                provenance=ProvenanceCreate(
                    source_name=source_name,
                    source_url_or_doi=str(item["source_url_or_doi"]),
                    confidence_level=ConfidenceLevel(item.get("confidence_level", ConfidenceLevel.HIGH.value)),
                    is_user_supplied=False,
                    license_tag=license_tag,
                    raw_snapshot_hash=snap_hash,
                ),
            ),
        )
        rule_count += 1

    return CuratedImportResult(
        source_name=source_name,
        ingredients_processed=ing_count,
        rules_added=rule_count,
        properties_added=0,
    )
