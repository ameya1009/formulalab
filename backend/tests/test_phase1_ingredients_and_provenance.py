"""Phase 1 unit tests: provenance, UNKNOWN handling, SourceCache versioning, bulk import, and connectors."""

import io

import httpx
import pandas as pd
import pytest
from app.core.database import Base
from app.ingestion.curated_importers import import_cosing_csv, import_regulatory_rules_json
from app.ingestion.incidecoder import INCIDecoderConnector
from app.ingestion.literature import CrossrefConnector, PubMedConnector
from app.ingestion.open_sources import OpenBeautyFactsConnector, OpenFDAConnector
from app.ingestion.pubchem import PubChemConnector
from app.models.enums import (
    UNKNOWN_VALUE,
    ConfidenceLevel,
    FunctionalRole,
    RegulatoryRegion,
    RegulatoryStatus,
)
from app.schemas.ingredient import IngredientCreate, IngredientPropertyCreate
from app.schemas.provenance import ProvenanceCreate
from app.services.ingredient_service import IngredientService
from app.services.provenance_service import ProvenanceService
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine


@pytest.fixture
async def db_session() -> AsyncSession:
    """In-memory SQLite async session for isolated Phase 1 tests."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session
    await engine.dispose()


@pytest.mark.asyncio
async def test_unknown_returned_when_property_missing(db_session: AsyncSession) -> None:
    svc = IngredientService(db_session)
    ing = await svc.create_ingredient(
        IngredientCreate(inci_name="Niacinamide", functional_roles=[FunctionalRole.ACTIVE])
    )
    lookup = await svc.lookup_property(ing.id, "noael")
    assert lookup.status == UNKNOWN_VALUE
    assert lookup.value == UNKNOWN_VALUE
    assert lookup.provenance is None


@pytest.mark.asyncio
async def test_property_with_provenance_and_user_supplied_flag(db_session: AsyncSession) -> None:
    svc = IngredientService(db_session)
    ing = await svc.create_ingredient(
        IngredientCreate(inci_name="Glycerin", functional_roles=[FunctionalRole.HUMECTANT])
    )
    await svc.add_property(
        ing.id,
        IngredientPropertyCreate(
            property_key="logp",
            value_numeric=-1.76,
            is_user_supplied=False,
            provenance=ProvenanceCreate(
                source_name="PubChem",
                source_url_or_doi="https://pubchem.ncbi.nlm.nih.gov/compound/753",
                confidence_level=ConfidenceLevel.HIGH,
                is_user_supplied=False,
                license_tag="Public Domain (NIH/NLM)",
            ),
        ),
    )
    lookup = await svc.lookup_property(ing.id, "logp")
    assert lookup.status == "FOUND"
    assert lookup.value == pytest.approx(-1.76)
    assert lookup.provenance is not None
    assert lookup.provenance.source_name == "PubChem"
    assert lookup.provenance.is_user_supplied is False


@pytest.mark.asyncio
async def test_bulk_csv_and_xlsx_import(db_session: AsyncSession) -> None:
    svc = IngredientService(db_session)
    csv_data = (
        b"inci_name,cas_number,functional_roles,hlb,cost_per_kg\n"
        b"Cetearyl Alcohol,67762-27-0,thickener,15.5,8.50\n"
        b"Caprylic/Capric Triglyceride,73398-61-5,emollient,,12.00\n"
    )

    summary = await svc.bulk_import_table(csv_data, "ingredients.csv")
    assert summary.created_ingredients == 2
    assert summary.properties_added == 3
    assert summary.errors == []

    ing = await svc.find_by_inci("Cetearyl Alcohol")
    assert ing is not None
    assert ing.is_user_supplied is True
    hlb = await svc.lookup_property(ing.id, "hlb")
    assert hlb.value == pytest.approx(15.5)
    assert hlb.provenance is not None
    assert hlb.provenance.is_user_supplied is True

    # Also test XLSX import updating existing ingredient
    df = pd.DataFrame([{"inci_name": "Cetearyl Alcohol", "required_hlb": 15.0}])
    buf = io.BytesIO()
    df.to_excel(buf, index=False)
    xlsx_summary = await svc.bulk_import_table(buf.getvalue(), "update.xlsx")
    assert xlsx_summary.updated_ingredients == 1
    assert xlsx_summary.properties_added == 1


@pytest.mark.asyncio
async def test_pubchem_connector_and_source_cache(db_session: AsyncSession) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(
            200,
            json={
                "PropertyTable": {
                    "Properties": [
                        {
                            "CID": 753,
                            "MolecularFormula": "C3H8O3",
                            "MolecularWeight": 92.09,
                            "XLogP": -1.8,
                            "CanonicalSMILES": "C(C(CO)O)O",
                            "TPSA": 60.7,
                            "HBondDonorCount": 3,
                            "HBondAcceptorCount": 3,
                        }
                    ]
                }
            },
        )

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        prov_svc = ProvenanceService(db_session)
        connector = PubChemConnector(prov_svc, client=client)

        first = await connector.fetch_by_name("Glycerin")
        second = await connector.fetch_by_name("Glycerin")

    assert calls == 1  # Second call served from SourceCache
    assert first is not None and second is not None
    assert first.pubchem_cid == 753
    assert first.molecular_formula == "C3H8O3"
    assert any(p.property_key == "logp" and p.value_numeric == pytest.approx(-1.8) for p in first.properties)


@pytest.mark.asyncio
async def test_literature_openfda_and_obf_connectors(db_session: AsyncSession) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "crossref.org" in url:
            return httpx.Response(
                200,
                json={"message": {"items": [{"DOI": "10.1000/test", "title": ["Niacinamide Study"]}]}},
            )
        if "esearch.fcgi" in url:
            return httpx.Response(200, json={"esearchresult": {"idlist": ["123456"]}})
        if "esummary.fcgi" in url:
            return httpx.Response(
                200, json={"result": {"123456": {"title": "Skin Barrier", "source": "JID", "pubdate": "2024"}}}
            )
        if "api.fda.gov" in url:
            return httpx.Response(
                200,
                json={
                    "results": [
                        {"openfda": {"brand_name": ["TestSun"]}, "active_ingredient": ["Zinc Oxide 15%"]}
                    ]
                },
            )
        return httpx.Response(
            200,
            json={"products": [{"code": "999", "product_name": "Hydra Cream", "brands": "LabBrand"}]},
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        prov_svc = ProvenanceService(db_session)
        cr = await CrossrefConnector(prov_svc, client=client).search_works("niacinamide")
        pm = await PubMedConnector(prov_svc, client=client).search_articles("niacinamide")
        fda = await OpenFDAConnector(prov_svc, client=client).search_otc_monograph_labels("Zinc Oxide")
        obf = await OpenBeautyFactsConnector(prov_svc, client=client).search_products_with_ingredient("Glycerin")

    assert cr[0]["doi"] == "10.1000/test"
    assert pm[0]["pmid"] == "123456"
    assert fda[0]["active_ingredient"] == ["Zinc Oxide 15%"]
    assert obf[0]["code"] == "999"


@pytest.mark.asyncio
async def test_cosing_and_curated_regulatory_importers(db_session: AsyncSession) -> None:
    svc = IngredientService(db_session)
    cosing_csv = (
        b"INCI name,CAS No,EC No,Function,Restriction\n"
        b"Salicylic Acid,69-72-7,200-712-3,Keratolytic,Annex III/98 max 2.0% rinse-off\n"
    )

    cosing_res = await import_cosing_csv(svc, cosing_csv)
    assert cosing_res.ingredients_processed == 1
    assert cosing_res.rules_added == 1
    assert cosing_res.properties_added == 1

    india_res = await import_regulatory_rules_json(
        svc,
        records=[
            {
                "inci_name": "Salicylic Acid",
                "region": RegulatoryRegion.INDIA_CDSCO_BIS.value,
                "status": RegulatoryStatus.RESTRICTED.value,
                "max_conc_pct": 2.0,
                "conditions_text": "India Cosmetics Rules 2020 / BIS IS 4707 Part 2",
                "source_url_or_doi": "https://cdsco.gov.in/",
            }
        ],
        source_name="India Cosmetics Rules 2020",
        license_tag="Government of India Public Notification",
        default_region=RegulatoryRegion.INDIA_CDSCO_BIS,
    )
    assert india_res.rules_added == 1

    ing = await svc.find_by_inci("Salicylic Acid")
    assert ing is not None
    assert len(ing.regulatory_rules) == 2


@pytest.mark.asyncio
async def test_incidecoder_connector_with_cache(db_session: AsyncSession) -> None:
    html = (
        "<html><body><h1>Niacinamide</h1>"
        '<a href="/ingredient-functions/skin-conditioning">Skin conditioning</a>'
        '<a href="/ingredient-functions/brightening">Brightening</a>'
        "Irritancy: <span>0</span> Comedogenicity: <span>0</span>"
        "</body></html>"
    )

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=html)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        prov_svc = ProvenanceService(db_session)
        conn = INCIDecoderConnector(prov_svc, client=client)
        res = await conn.fetch_by_inci("Niacinamide")

    assert res is not None
    assert res["source_name"] == "INCIDecoder"
    assert "Brightening" in res["functions"]
    assert res["irritancy"] == "0"
