"""Pydantic schemas for ingredients, properties, regulatory rules, and bulk import."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import UNKNOWN_VALUE, FunctionalRole, RegulatoryRegion, RegulatoryStatus
from app.schemas.provenance import ProvenanceCreate, ProvenanceOut


class IngredientPropertyCreate(BaseModel):
    """Add a single property to an ingredient with mandatory provenance."""

    property_key: str = Field(..., min_length=1, max_length=100)
    value_numeric: float | None = None
    value_text: str | None = None
    unit: str | None = None
    condition_notes: str | None = None
    is_user_supplied: bool = False
    provenance: ProvenanceCreate


class IngredientPropertyOut(BaseModel):
    """Property value with its attached provenance record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    property_key: str
    value_numeric: float | None = None
    value_text: str | None = None
    unit: str | None = None
    condition_notes: str | None = None
    is_user_supplied: bool
    provenance: ProvenanceOut


class RegulatoryRuleCreate(BaseModel):
    """Add a regional regulatory rule with mandatory provenance."""

    region: RegulatoryRegion
    status: RegulatoryStatus
    max_conc_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    product_scope: str | None = None
    conditions_text: str | None = None
    is_user_supplied: bool = False
    provenance: ProvenanceCreate


class RegulatoryRuleOut(BaseModel):
    """Regulatory rule with provenance."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    region: str
    status: str
    max_conc_pct: float | None = None
    product_scope: str | None = None
    conditions_text: str | None = None
    is_user_supplied: bool
    provenance: ProvenanceOut


class IngredientCreate(BaseModel):
    """Create a canonical or user-supplied ingredient."""

    inci_name: str = Field(..., min_length=1, max_length=256)
    common_name: str | None = None
    cas_number: str | None = None
    ec_number: str | None = None
    pubchem_cid: int | None = None
    smiles: str | None = None
    molecular_formula: str | None = None
    functional_roles: list[FunctionalRole] = Field(default_factory=list)
    workspace_id: uuid.UUID | None = None
    is_user_supplied: bool = False


class IngredientOut(BaseModel):
    """Full ingredient record with properties, regulatory rules, and missing-key status."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    inci_name: str
    common_name: str | None = None
    cas_number: str | None = None
    ec_number: str | None = None
    pubchem_cid: int | None = None
    smiles: str | None = None
    molecular_formula: str | None = None
    functional_roles: list[str]
    is_user_supplied: bool
    created_at: datetime
    properties: list[IngredientPropertyOut] = Field(default_factory=list)
    regulatory_rules: list[RegulatoryRuleOut] = Field(default_factory=list)


class PropertyLookupResponse(BaseModel):
    """Explicit lookup result returning UNKNOWN if no authoritative value exists."""

    ingredient_id: uuid.UUID
    property_key: str
    status: str = Field(description="'FOUND' or 'UNKNOWN'")
    value: float | str = UNKNOWN_VALUE
    unit: str | None = None
    provenance: ProvenanceOut | None = None


class BulkImportSummary(BaseModel):
    """Summary of a CSV/XLSX bulk ingredient import."""

    created_ingredients: int
    updated_ingredients: int
    properties_added: int
    errors: list[str] = Field(default_factory=list)
