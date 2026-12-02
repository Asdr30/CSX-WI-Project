from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum as SqlEnum, Float, Index, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.lead_event import LeadEvent
    from app.models.webhook_delivery import WebhookDelivery

class LeadStatus(str, enum.Enum):
    PROCESSING = "PROCESSING"
    AUTO_QUALIFIED = "AUTO_QUALIFIED"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class LeadIntent(str, enum.Enum):
    SALES = "SALES"
    PARTNERSHIP = "PARTNERSHIP"
    SUPPORT = "SUPPORT"
    SPAM = "SPAM"
    UNKNOWN = "UNKNOWN"


class UrgencyLevel(str, enum.Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class Lead(Base):
    __tablename__ = "leads"

    __table_args__ = (
        Index("ix_leads_status_created_at", "status", "created_at"),
        Index("ix_leads_email", "email"),
        Index("ix_leads_dedupe_fingerprint", "dedupe_fingerprint"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    source: Mapped[str] = mapped_column(String(50), nullable=False)
    external_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)

    status: Mapped[LeadStatus] = mapped_column(
        SqlEnum(LeadStatus, name="lead_status"),
        default=LeadStatus.PROCESSING,
        nullable=False,
    )

    contact_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    company_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    company_domain: Mapped[str | None] = mapped_column(String(255), nullable=True)

    intent: Mapped[LeadIntent] = mapped_column(
        SqlEnum(LeadIntent, name="lead_intent"),
        default=LeadIntent.UNKNOWN,
        nullable=False,
    )

    urgency: Mapped[UrgencyLevel] = mapped_column(
        SqlEnum(UrgencyLevel, name="urgency_level"),
        default=UrgencyLevel.LOW,
        nullable=False,
    )

    budget: Mapped[str | None] = mapped_column(String(255), nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    confidence_score: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )

    missing_fields: Mapped[list[str]] = mapped_column(
        JSONB,
        default=list,
        nullable=False,
    )

    enrichment_data: Mapped[dict] = mapped_column(
        JSONB,
        default=dict,
        nullable=False,
    )

    routing_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    dedupe_fingerprint: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    is_duplicate: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    processing_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    events: Mapped[list["LeadEvent"]] = relationship(
        "LeadEvent",
        back_populates="lead",
        cascade="all, delete-orphan",
    )

    webhook_deliveries: Mapped[list["WebhookDelivery"]] = relationship(
        "WebhookDelivery",
        back_populates="lead",
        cascade="all, delete-orphan",
    )