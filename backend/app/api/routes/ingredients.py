"""Ingredient, provenance lookup, bulk import, and external enrichment API routes."""

import asyncio
import uuid

import httpx
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.ingestion.curated_importers import import_cosing_csv
from app.ingestion.incidecoder import INCIDecoderConnector
from app.ingestion.literature import CrossrefConnector, PubMedConnector
from app.ingestion.open_sources import OpenBeautyFactsConnector, OpenFDAConnector
from app.ingestion.pubchem import PubChemConnector
from app.schemas.ingredient import (
    BulkImportSummary,
    IngredientCreate,
    IngredientOut,
    IngredientPropertyCreate,
    IngredientPropertyOut,
    PropertyLookupResponse,
    RegulatoryRuleCreate,
    RegulatoryRuleOut,
)
from app.schemas.provenance import ProvenanceCreate
from app.services.ingredient_service import IngredientService
from app.services.provenance_service import ProvenanceService

router = APIRouter(prefix="/ingredients", tags=["ingredients"])


class _NoopCacheProvenanceService:
    """In-memory fallback when PostgreSQL is offline during local live dev."""

    async def get_cached_payload(self, source_name: str, query_key: str) -> None:
        return None

    async def store_cached_payload(self, **kwargs: object) -> None:
        return None


@router.get("/fetch-authoritative")
async def fetch_authoritative_ingredient_data(
    inci: str = Query(..., min_length=2, description="INCI name to look up across governed/authentic sources"),
) -> dict:
    """Query PubChem, INCIDecoder, OpenFDA, Open Beauty Facts, Crossref, and PubMed live."""
    prov_svc = _NoopCacheProvenanceService()
    pubchem = PubChemConnector(prov_svc)  # type: ignore[arg-type]
    incidecoder = INCIDecoderConnector(prov_svc)  # type: ignore[arg-type]
    openfda = OpenFDAConnector(prov_svc)  # type: ignore[arg-type]
    obf = OpenBeautyFactsConnector(prov_svc)  # type: ignore[arg-type]
    crossref = CrossrefConnector(prov_svc)  # type: ignore[arg-type]
    pubmed = PubMedConnector(prov_svc)  # type: ignore[arg-type]

    async def _safe(coro):  # type: ignore[no-untyped-def]
        try:
            return await coro
        except (httpx.HTTPError, ValueError):
            return None

    pc_res, inci_res, fda_res, obf_res, cr_res, pm_res = await asyncio.gather(
        _safe(pubchem.fetch_by_name(inci)),
        _safe(incidecoder.fetch_by_inci(inci)),
        _safe(openfda.search_otc_monograph_labels(inci, limit=3)),
        _safe(obf.search_products_with_ingredient(inci, page_size=3)),
        _safe(crossref.search_works(inci, rows=3)),
        _safe(pubmed.search_articles(inci, retmax=3)),
    )

    return {
        "inci_name": inci.strip(),
        "pubchem": {
            "found": pc_res is not None,
            "source_url": pc_res.source_url_or_doi if pc_res else None,
            "pubchem_cid": pc_res.pubchem_cid if pc_res else None,
            "molecular_formula": pc_res.molecular_formula if pc_res else "UNKNOWN",
            "smiles": pc_res.smiles if pc_res else "UNKNOWN",
            "properties": [
                {"key": p.property_key, "value": p.value_numeric, "unit": p.unit}
                for p in (pc_res.properties if pc_res else [])
            ],
        },
        "incidecoder": inci_res or {"found": False},
        "openfda_otc": fda_res or [],
        "open_beauty_facts": obf_res or [],
        "literature": {
            "crossref": cr_res or [],
            "pubmed": pm_res or [],
        },
    }


@router.post("", response_model=IngredientOut, status_code=status.HTTP_201_CREATED)
async def create_ingredient(payload: IngredientCreate, db: AsyncSession = Depends(get_db)) -> IngredientOut:
    svc = IngredientService(db)
    existing = await svc.find_by_inci(payload.inci_name)
    if existing is not None:
        raise HTTPException(status_code=409, detail=f"Ingredient '{payload.inci_name}' already exists.")
    ing = await svc.create_ingredient(payload)
    await db.commit()
    return IngredientOut.model_validate(ing)


@router.get("", response_model=list[IngredientOut])
async def list_ingredients(
    q: str | None = Query(default=None, description="Filter by INCI or common name"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> list[IngredientOut]:
    svc = IngredientService(db)
    items = await svc.list_ingredients(query=q, limit=limit, offset=offset)
    return [IngredientOut.model_validate(item) for item in items]


@router.get("/{ingredient_id}", response_model=IngredientOut)
async def get_ingredient(ingredient_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> IngredientOut:
    svc = IngredientService(db)
    ing = await svc.get_ingredient(ingredient_id)
    if ing is None:
        raise HTTPException(status_code=404, detail="Ingredient not found.")
    return IngredientOut.model_validate(ing)


@router.post("/{ingredient_id}/properties", response_model=IngredientPropertyOut, status_code=201)
async def add_property(
    ingredient_id: uuid.UUID,
    payload: IngredientPropertyCreate,
    db: AsyncSession = Depends(get_db),
) -> IngredientPropertyOut:
    svc = IngredientService(db)
    ing = await svc.get_ingredient(ingredient_id)
    if ing is None:
        raise HTTPException(status_code=404, detail="Ingredient not found.")
    prop = await svc.add_property(ingredient_id, payload)
    await db.commit()
    await db.refresh(prop, ["provenance"])
    return IngredientPropertyOut.model_validate(prop)


@router.get("/{ingredient_id}/properties/{property_key}", response_model=PropertyLookupResponse)
async def lookup_property(
    ingredient_id: uuid.UUID,
    property_key: str,
    db: AsyncSession = Depends(get_db),
) -> PropertyLookupResponse:
    """Return property value + provenance, or explicit UNKNOWN when absent."""
    svc = IngredientService(db)
    ing = await svc.get_ingredient(ingredient_id)
    if ing is None:
        raise HTTPException(status_code=404, detail="Ingredient not found.")
    return await svc.lookup_property(ingredient_id, property_key)


@router.post("/{ingredient_id}/regulatory-rules", response_model=RegulatoryRuleOut, status_code=201)
async def add_regulatory_rule(
    ingredient_id: uuid.UUID,
    payload: RegulatoryRuleCreate,
    db: AsyncSession = Depends(get_db),
) -> RegulatoryRuleOut:
    svc = IngredientService(db)
    ing = await svc.get_ingredient(ingredient_id)
    if ing is None:
        raise HTTPException(status_code=404, detail="Ingredient not found.")
    rule = await svc.add_regulatory_rule(ingredient_id, payload)
    await db.commit()
    await db.refresh(rule, ["provenance"])
    return RegulatoryRuleOut.model_validate(rule)


MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB


async def _read_bounded_upload(file: UploadFile, allowed_exts: tuple[str, ...]) -> bytes:
    filename = (file.filename or "").lower()
    if not filename.endswith(allowed_exts):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type. Allowed: {', '.join(allowed_exts)}",
        )
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Upload exceeds {MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit.",
        )
    return content


@router.post("/bulk-import", response_model=BulkImportSummary)
async def bulk_import_ingredients(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
) -> BulkImportSummary:
    """Bulk-import user-supplied ingredients and properties from CSV or XLSX."""
    content = await _read_bounded_upload(file, (".csv", ".xlsx"))
    svc = IngredientService(db)
    summary = await svc.bulk_import_table(content, file.filename or "upload.csv")
    await db.commit()
    return summary


@router.post("/ingest/cosing-csv")
async def ingest_cosing_csv(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Import an official EU CosIng CSV export with full EC provenance."""
    content = await _read_bounded_upload(file, (".csv",))
    svc = IngredientService(db)
    res = await import_cosing_csv(svc, content)
    await db.commit()
    return {
        "source_name": res.source_name,
        "ingredients_processed": res.ingredients_processed,
        "rules_added": res.rules_added,
        "properties_added": res.properties_added,
    }


@router.post("/{ingredient_id}/enrich/pubchem", response_model=IngredientOut)
async def enrich_from_pubchem(ingredient_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> IngredientOut:
    """Fetch authoritative physicochemical descriptors from PubChem PUG-REST."""
    ing_svc = IngredientService(db)
    ing = await ing_svc.get_ingredient(ingredient_id)
    if ing is None:
        raise HTTPException(status_code=404, detail="Ingredient not found.")

    prov_svc = ProvenanceService(db)
    connector = PubChemConnector(prov_svc)
    data = await connector.fetch_by_name(ing.inci_name)
    if data is None:
        raise HTTPException(status_code=404, detail=f"No PubChem match for '{ing.inci_name}'.")

    if data.pubchem_cid and not ing.pubchem_cid:
        ing.pubchem_cid = data.pubchem_cid
    if data.smiles and not ing.smiles:
        ing.smiles = data.smiles
    if data.molecular_formula and not ing.molecular_formula:
        ing.molecular_formula = data.molecular_formula

    for prop in data.properties:
        await ing_svc.add_property(
            ing.id,
            IngredientPropertyCreate(
                property_key=prop.property_key,
                value_numeric=prop.value_numeric,
                value_text=prop.value_text,
                unit=prop.unit,
                is_user_supplied=False,
                provenance=ProvenanceCreate(
                    source_name=data.source_name,
                    source_url_or_doi=data.source_url_or_doi,
                    confidence_level=data.confidence_level,
                    is_user_supplied=False,
                    license_tag=data.license_tag,
                    raw_snapshot_hash=data.raw_snapshot_hash,
                ),
            ),
        )
    await db.commit()
    refreshed = await ing_svc.get_ingredient(ing.id)
    return IngredientOut.model_validate(refreshed)


@router.get("/literature/search")
async def search_literature(
    q: str = Query(..., min_length=2),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Search Crossref and PubMed for peer-reviewed evidence citations."""
    prov_svc = ProvenanceService(db)
    crossref = CrossrefConnector(prov_svc)
    pubmed = PubMedConnector(prov_svc)
    doi_hits = await crossref.search_works(q, rows=5)
    pm_hits = await pubmed.search_articles(q, retmax=5)
    await db.commit()
    return {"crossref": doi_hits, "pubmed": pm_hits}
