"""Pydantic schemas for provenance and source-cache responses."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import ConfidenceLevel


class ProvenanceCreate(BaseModel):
    """Input payload to record an authoritative or user-supplied provenance entry."""

    source_name: str = Field(..., min_length=1, max_length=120)
    source_url_or_doi: str = Field(..., min_length=1)
    confidence_level: ConfidenceLevel
    is_user_supplied: bool = False
    license_tag: str | None = None
    raw_snapshot_hash: str | None = None
    parser_version: str = "1.0.0"
    notes: str | None = None


class ProvenanceOut(BaseModel):
    """Serialized provenance metadata shown on UI click-through."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    source_name: str
    source_url_or_doi: str
    retrieved_at: datetime
    confidence_level: str
    is_user_supplied: bool
    license_tag: str | None = None
    raw_snapshot_hash: str | None = None
    parser_version: str
    notes: str | None = None
