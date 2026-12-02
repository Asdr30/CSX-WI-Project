from __future__ import annotations

import enum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.enrichment import EnrichmentResult
from app.schemas.lead import ExtractedLead


class LeadSource(str, enum.Enum):
    EMAIL = "email"
    FORM = "form"
    DM = "dm"
    TRANSCRIPT = "transcript"


class IngestRequest(BaseModel):
    """
    Request body for POST /api/ingest.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    source: LeadSource
    raw_text: str = Field(
        min_length=1,
        max_length=15000,
    )

    external_id: str | None = Field(
        default=None,
        max_length=255,
    )

    @field_validator("raw_text")
    @classmethod
    def raw_text_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("raw_text must not be empty.")

        return value


class IngestResponseStatus(str, enum.Enum):
    AUTO_QUALIFIED = "AUTO_QUALIFIED"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    REJECTED = "REJECTED"


class IngestResponse(BaseModel):
    """
    Exact successful response body for POST /api/ingest.
    """

    lead_id: UUID
    status: IngestResponseStatus

    extracted: ExtractedLead
    enrichment: EnrichmentResult

    routing_reason: str = Field(min_length=1)