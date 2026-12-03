from __future__ import annotations

from datetime import datetime
from typing import ClassVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.lead import LeadIntent, LeadStatus, UrgencyLevel
from app.models.webhook_delivery import WebhookDeliveryStatus
from app.schemas.enrichment import EnrichmentResult


class ExtractedLead(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    nullable_fields: ClassVar[set[str]] = {
        "contact_name",
        "email",
        "company_name",
        "company_domain",
        "budget",
    }

    contact_name: str | None = Field(default=None, max_length=255)
    email: str | None = Field(default=None, max_length=255)
    company_name: str | None = Field(default=None, max_length=255)
    company_domain: str | None = Field(default=None, max_length=255)

    intent: LeadIntent = LeadIntent.UNKNOWN
    urgency: UrgencyLevel = UrgencyLevel.LOW

    budget: str | None = Field(default=None, max_length=255)
    summary: str = Field(min_length=1, max_length=2000)
    confidence_score: float = Field(ge=0.0, le=1.0)
    missing_fields: list[str] = Field(default_factory=list)

    @field_validator(
        "contact_name",
        "email",
        "company_name",
        "company_domain",
        "budget",
        mode="before",
    )
    @classmethod
    def convert_blank_values_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("missing_fields")
    @classmethod
    def validate_missing_field_names(cls, value: list[str]) -> list[str]:
        cleaned_fields = list(dict.fromkeys(field.strip() for field in value))

        invalid_fields = set(cleaned_fields) - cls.nullable_fields
        if invalid_fields:
            raise ValueError(
                f"missing_fields contains unsupported fields: {sorted(invalid_fields)}"
            )

        return cleaned_fields

    @model_validator(mode="after")
    def validate_missing_values(self) -> "ExtractedLead":
        for field_name in self.missing_fields:
            if getattr(self, field_name) is not None:
                raise ValueError(
                    f"{field_name} is listed as missing but contains a value."
                )

        for field_name in self.nullable_fields:
            if (
                getattr(self, field_name) is None
                and field_name not in self.missing_fields
            ):
                raise ValueError(
                    f"{field_name} is null and must be listed in missing_fields."
                )

        return self


class AuditEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    event_type: str
    message: str
    event_data: dict
    created_at: datetime


class WebhookDeliveryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    destination_url: str
    trigger: str
    delivery_status: WebhookDeliveryStatus
    response_status_code: int | None
    response_body: str | None
    error_message: str | None
    created_at: datetime


class LeadListItem(BaseModel):
    id: UUID
    source: str
    status: LeadStatus
    contact_name: str | None
    email: str | None
    company_name: str | None
    intent: LeadIntent
    urgency: UrgencyLevel
    confidence_score: float
    is_duplicate: bool
    created_at: datetime


class LeadDetailResponse(BaseModel):
    id: UUID
    source: str
    external_id: str | None
    raw_text: str

    status: LeadStatus
    extracted: ExtractedLead
    enrichment: EnrichmentResult

    routing_reason: str | None
    is_duplicate: bool
    processing_error: str | None

    created_at: datetime
    updated_at: datetime

    events: list[AuditEventResponse] = Field(default_factory=list)
    webhook_deliveries: list[WebhookDeliveryResponse] = Field(
        default_factory=list
    )


class LeadUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    contact_name: str | None = Field(default=None, max_length=255)
    email: str | None = Field(default=None, max_length=255)
    company_name: str | None = Field(default=None, max_length=255)
    company_domain: str | None = Field(default=None, max_length=255)

    intent: LeadIntent | None = None
    urgency: UrgencyLevel | None = None

    budget: str | None = Field(default=None, max_length=255)
    summary: str | None = Field(default=None, min_length=1, max_length=2000)
    confidence_score: float | None = Field(default=None, ge=0.0, le=1.0)
    missing_fields: list[str] | None = None


class ReviewActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    notes: str | None = Field(default=None, max_length=2000)