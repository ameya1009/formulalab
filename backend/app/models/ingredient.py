"""Ingredient, property-with-provenance, and regulatory rule ORM models."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, JSONType


def utc_now() -> datetime:
    return datetime.now(UTC)


class Ingredient(Base):
    """Canonical cosmetic ingredient entry."""

    __tablename__ = "ingredients"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    inci_name: Mapped[str] = mapped_column(String(256), nullable=False, index=True)
    common_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    cas_number: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    ec_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    pubchem_cid: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    smiles: Mapped[str | None] = mapped_column(Text, nullable=True)
    molecular_formula: Mapped[str | None] = mapped_column(String(128), nullable=True)
    functional_roles: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("workspaces.id"), nullable=True)
    is_user_supplied: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    properties: Mapped[list["IngredientProperty"]] = relationship(
        back_populates="ingredient", cascade="all, delete-orphan"
    )
    regulatory_rules: Mapped[list["RegulatoryRule"]] = relationship(
        back_populates="ingredient", cascade="all, delete-orphan"
    )


class IngredientProperty(Base):
    """Single physicochemical or toxicological property linked to a ProvenanceRecord."""

    __tablename__ = "ingredient_properties"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    ingredient_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("ingredients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    property_key: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    value_numeric: Mapped[float | None] = mapped_column(Float, nullable=True)
    value_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    unit: Mapped[str | None] = mapped_column(String(64), nullable=True)
    condition_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_user_supplied: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    provenance_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("provenance_records.id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    ingredient: Mapped["Ingredient"] = relationship(back_populates="properties")
    provenance = relationship("ProvenanceRecord")


class RegulatoryRule(Base):
    """Jurisdiction-specific regulatory status and concentration limit."""

    __tablename__ = "regulatory_rules"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    ingredient_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("ingredients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    region: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    max_conc_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    product_scope: Mapped[str | None] = mapped_column(String(120), nullable=True)
    conditions_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_user_supplied: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    provenance_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("provenance_records.id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    ingredient: Mapped["Ingredient"] = relationship(back_populates="regulatory_rules")
    provenance = relationship("ProvenanceRecord")
