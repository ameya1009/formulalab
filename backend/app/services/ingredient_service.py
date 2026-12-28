"""Ingredient registry, property-with-provenance, and bulk CSV/XLSX import service."""

import io
import uuid

import pandas as pd
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.enums import UNKNOWN_VALUE, ConfidenceLevel
from app.models.ingredient import Ingredient, IngredientProperty, RegulatoryRule
from app.schemas.ingredient import (
    BulkImportSummary,
    IngredientCreate,
    IngredientPropertyCreate,
    PropertyLookupResponse,
    RegulatoryRuleCreate,
)
from app.schemas.provenance import ProvenanceCreate, ProvenanceOut
from app.services.provenance_service import ProvenanceService, compute_snapshot_hash


class IngredientService:
    """Handles ingredient CRUD, strict provenance attachment, and bulk imports."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.provenance_svc = ProvenanceService(db)

    async def create_ingredient(self, data: IngredientCreate) -> Ingredient:
        """Create a new ingredient record."""
        ing = Ingredient(
            inci_name=data.inci_name.strip(),
            common_name=data.common_name.strip() if data.common_name else None,
            cas_number=data.cas_number.strip() if data.cas_number else None,
            ec_number=data.ec_number.strip() if data.ec_number else None,
            pubchem_cid=data.pubchem_cid,
            smiles=data.smiles,
            molecular_formula=data.molecular_formula,
            functional_roles=[r.value for r in data.functional_roles],
            workspace_id=data.workspace_id,
            is_user_supplied=data.is_user_supplied,
        )
        self.db.add(ing)
        await self.db.flush()
        return await self.get_ingredient(ing.id)  # type: ignore[return-value]

    async def get_ingredient(self, ingredient_id: uuid.UUID) -> Ingredient | None:
        """Fetch an ingredient with all properties, regulatory rules, and provenance."""
        stmt = (
            select(Ingredient)
            .where(Ingredient.id == ingredient_id)
            .options(
                selectinload(Ingredient.properties).selectinload(IngredientProperty.provenance),
                selectinload(Ingredient.regulatory_rules).selectinload(RegulatoryRule.provenance),
            )
        )
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    async def find_by_inci(self, inci_name: str) -> Ingredient | None:
        """Case-insensitive lookup by INCI name."""
        stmt = (
            select(Ingredient)
            .where(Ingredient.inci_name.ilike(inci_name.strip()))
            .options(
                selectinload(Ingredient.properties).selectinload(IngredientProperty.provenance),
                selectinload(Ingredient.regulatory_rules).selectinload(RegulatoryRule.provenance),
            )
        )
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    async def list_ingredients(self, query: str | None = None, limit: int = 50, offset: int = 0) -> list[Ingredient]:
        """List ingredients, optionally filtering by INCI or common name."""
        stmt = (
            select(Ingredient)
            .options(
                selectinload(Ingredient.properties).selectinload(IngredientProperty.provenance),
                selectinload(Ingredient.regulatory_rules).selectinload(RegulatoryRule.provenance),
            )
            .order_by(Ingredient.inci_name)
            .limit(limit)
            .offset(offset)
        )
        if query:
            pattern = f"%{query.strip()}%"
            stmt = stmt.where(Ingredient.inci_name.ilike(pattern) | Ingredient.common_name.ilike(pattern))
        res = await self.db.execute(stmt)
        return list(res.scalars().all())

    async def add_property(
        self, ingredient_id: uuid.UUID, data: IngredientPropertyCreate
    ) -> IngredientProperty:
        """Attach a physicochemical/toxicological property with mandatory provenance."""
        prov = await self.provenance_svc.create_provenance(data.provenance)
        prop = IngredientProperty(
            ingredient_id=ingredient_id,
            property_key=data.property_key.strip(),
            value_numeric=data.value_numeric,
            value_text=data.value_text,
            unit=data.unit,
            condition_notes=data.condition_notes,
            is_user_supplied=data.is_user_supplied or data.provenance.is_user_supplied,
            provenance_id=prov.id,
        )
        self.db.add(prop)
        await self.db.flush()
        return prop

    async def add_regulatory_rule(
        self, ingredient_id: uuid.UUID, data: RegulatoryRuleCreate
    ) -> RegulatoryRule:
        """Attach a regional regulatory rule with mandatory provenance."""
        prov = await self.provenance_svc.create_provenance(data.provenance)
        rule = RegulatoryRule(
            ingredient_id=ingredient_id,
            region=data.region.value,
            status=data.status.value,
            max_conc_pct=data.max_conc_pct,
            product_scope=data.product_scope,
            conditions_text=data.conditions_text,
            is_user_supplied=data.is_user_supplied or data.provenance.is_user_supplied,
            provenance_id=prov.id,
        )
        self.db.add(rule)
        await self.db.flush()
        return rule

    async def lookup_property(self, ingredient_id: uuid.UUID, property_key: str) -> PropertyLookupResponse:
        """Return the property value with provenance, or explicit UNKNOWN if absent."""
        stmt = (
            select(IngredientProperty)
            .where(
                IngredientProperty.ingredient_id == ingredient_id,
                IngredientProperty.property_key == property_key,
            )
            .options(selectinload(IngredientProperty.provenance))
            .order_by(IngredientProperty.is_user_supplied.asc(), IngredientProperty.created_at.desc())
            .limit(1)
        )
        res = await self.db.execute(stmt)
        prop = res.scalar_one_or_none()
        if prop is None or (prop.value_numeric is None and prop.value_text is None):
            return PropertyLookupResponse(
                ingredient_id=ingredient_id,
                property_key=property_key,
                status=UNKNOWN_VALUE,
                value=UNKNOWN_VALUE,
                unit=None,
                provenance=None,
            )
        val: float | str = prop.value_numeric if prop.value_numeric is not None else (prop.value_text or UNKNOWN_VALUE)
        return PropertyLookupResponse(
            ingredient_id=ingredient_id,
            property_key=property_key,
            status="FOUND",
            value=val,
            unit=prop.unit,
            provenance=ProvenanceOut.model_validate(prop.provenance),
        )

    async def bulk_import_table(
        self, file_bytes: bytes, filename: str, workspace_id: uuid.UUID | None = None
    ) -> BulkImportSummary:
        """Import ingredients and optional numeric properties from CSV or XLSX as user-supplied."""
        lower = filename.lower()
        if lower.endswith(".csv"):
            df = pd.read_csv(io.BytesIO(file_bytes))
        elif lower.endswith((".xlsx", ".xls")):
            df = pd.read_excel(io.BytesIO(file_bytes))
        else:
            return BulkImportSummary(
                created_ingredients=0,
                updated_ingredients=0,
                properties_added=0,
                errors=[f"Unsupported file format: {filename}. Use .csv or .xlsx."],
            )

        df.columns = [str(c).strip().lower() for c in df.columns]
        if "inci_name" not in df.columns:
            return BulkImportSummary(
                created_ingredients=0,
                updated_ingredients=0,
                properties_added=0,
                errors=["Missing required column: 'inci_name'."],
            )

        created = 0
        updated = 0
        props_added = 0
        errors: list[str] = []
        snapshot_hash = compute_snapshot_hash(file_bytes)

        numeric_prop_cols = [
            ("hlb", None),
            ("required_hlb", None),
            ("ph_min", "pH"),
            ("ph_max", "pH"),
            ("logp", None),
            ("cost_per_kg", "USD/kg"),
            ("spreading_value", "mm2/10min"),
        ]

        for idx, row in df.iterrows():
            raw_inci = row.get("inci_name")
            if pd.isna(raw_inci) or not str(raw_inci).strip():
                errors.append(f"Row {idx + 2}: empty inci_name skipped.")
                continue
            inci_name = str(raw_inci).strip()
            existing = await self.find_by_inci(inci_name)
            roles_raw = row.get("functional_roles")
            roles = (
                [r.strip().lower() for r in str(roles_raw).split(",") if r.strip()]
                if not pd.isna(roles_raw)
                else []
            )
            cas_val = None if pd.isna(row.get("cas_number")) else str(row.get("cas_number")).strip()

            if existing is None:
                ing = Ingredient(
                    inci_name=inci_name,
                    cas_number=cas_val,
                    functional_roles=roles,
                    workspace_id=workspace_id,
                    is_user_supplied=True,
                )
                self.db.add(ing)
                await self.db.flush()
                created += 1
            else:
                ing = existing
                if cas_val and not ing.cas_number:
                    ing.cas_number = cas_val
                if roles:
                    ing.functional_roles = sorted(set(ing.functional_roles) | set(roles))
                updated += 1

            for col_name, unit in numeric_prop_cols:
                if col_name in df.columns and not pd.isna(row.get(col_name)):
                    try:
                        val = float(row.get(col_name))
                    except (TypeError, ValueError):
                        errors.append(f"Row {idx + 2} ({inci_name}): invalid numeric '{col_name}'.")
                        continue
                    await self.add_property(
                        ing.id,
                        IngredientPropertyCreate(
                            property_key=col_name,
                            value_numeric=val,
                            unit=unit,
                            is_user_supplied=True,
                            provenance=ProvenanceCreate(
                                source_name=f"User Bulk Import ({filename})",
                                source_url_or_doi=f"upload://{filename}#row={idx + 2}",
                                confidence_level=ConfidenceLevel.USER_SUPPLIED,
                                is_user_supplied=True,
                                raw_snapshot_hash=snapshot_hash,
                            ),
                        ),
                    )
                    props_added += 1

        return BulkImportSummary(
            created_ingredients=created,
            updated_ingredients=updated,
            properties_added=props_added,
            errors=errors,
        )
