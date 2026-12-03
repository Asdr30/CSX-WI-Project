from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.lead_event import LeadEvent


def record_audit_event(
    db: Session,
    lead_id: UUID,
    event_type: str,
    message: str,
    event_data: dict[str, Any] | None = None,
) -> LeadEvent:
    """
    Add one audit event to the current database transaction.

    This function does not commit. The caller controls the transaction so
    the lead update and its audit event either save together or fail together.
    """

    event = LeadEvent(
        lead_id=lead_id,
        event_type=event_type,
        message=message,
        event_data=event_data or {},
    )

    db.add(event)
    db.flush()

    return event