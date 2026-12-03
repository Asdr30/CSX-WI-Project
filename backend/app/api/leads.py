from __future__ import annotations

import csv
import io
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.database import get_db
from app.models.lead import Lead, LeadStatus
from app.schemas.ingest import IngestRequest, IngestResponse
from app.schemas.lead import (
    AuditEventResponse,
    LeadDetailResponse,
    LeadListItem,
    LeadUpdateRequest,
    ReviewActionRequest,
    WebhookDeliveryResponse,
)
from app.services.audit import record_audit_event
from app.services.csv_processor import process_csv_batch
from app.services.pipeline import (
    lead_to_extracted_schema,
    lead_to_ingest_response,
    process_lead,
)
from app.services.webhook import send_lead_webhook


router = APIRouter(tags=["leads"])


def get_lead_or_404(
    db: Session,
    lead_id: UUID,
    include_trace: bool = False,
) -> Lead:
    query = select(Lead).where(Lead.id == lead_id)

    if include_trace:
        query = query.options(
            selectinload(Lead.events),
            selectinload(Lead.webhook_deliveries),
        )

    lead = db.scalar(query)

    if not lead:
        raise HTTPException(
            status_code=404,
            detail="Lead not found.",
        )

    return lead


def lead_to_list_item(lead: Lead) -> LeadListItem:
    return LeadListItem(
        id=lead.id,
        source=lead.source,
        status=lead.status,
        contact_name=lead.contact_name,
        email=lead.email,
        company_name=lead.company_name,
        intent=lead.intent,
        urgency=lead.urgency,
        confidence_score=lead.confidence_score,
        is_duplicate=lead.is_duplicate,
        created_at=lead.created_at,
    )


def lead_to_detail_response(lead: Lead) -> LeadDetailResponse:
    events = sorted(
        lead.events,
        key=lambda event: event.created_at,
    )

    deliveries = sorted(
        lead.webhook_deliveries,
        key=lambda delivery: delivery.created_at,
    )

    return LeadDetailResponse(
        id=lead.id,
        source=lead.source,
        external_id=lead.external_id,
        raw_text=lead.raw_text,
        status=lead.status,
        extracted=lead_to_extracted_schema(lead),
        enrichment=lead.enrichment_data,
        routing_reason=lead.routing_reason,
        is_duplicate=lead.is_duplicate,
        processing_error=lead.processing_error,
        created_at=lead.created_at,
        updated_at=lead.updated_at,
        events=[
            AuditEventResponse.model_validate(event)
            for event in events
        ],
        webhook_deliveries=[
            WebhookDeliveryResponse.model_validate(delivery)
            for delivery in deliveries
        ],
    )


@router.post(
    "",
    response_model=IngestResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_lead(
    payload: IngestRequest,
    db: Session = Depends(get_db),
) -> IngestResponse:
    lead = await process_lead(db, payload)
    return lead_to_ingest_response(lead)


@router.post("/bulk")
async def upload_csv(
    file: UploadFile = File(...),
) -> dict:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=400,
            detail="Upload a valid .csv file.",
        )

    file_content = await file.read()

    if len(file_content) > 1_000_000:
        raise HTTPException(
            status_code=400,
            detail="CSV file exceeds the 1 MB upload limit.",
        )

    try:
        rows = await process_csv_batch(file_content)

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    return {
        "total_rows": len(rows),
        "succeeded": sum(row["success"] for row in rows),
        "failed": sum(not row["success"] for row in rows),
        "duplicates": sum(
            row["success"] and row["is_duplicate"]
            for row in rows
        ),
        "rows": rows,
    }


@router.get("/export.csv")
def export_leads_csv(
    status_filter: LeadStatus | None = Query(
        default=None,
        alias="status",
    ),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    query = select(Lead).order_by(Lead.created_at.desc())

    if status_filter:
        query = query.where(Lead.status == status_filter)

    leads = list(db.scalars(query))

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow(
        [
            "id",
            "source",
            "status",
            "contact_name",
            "email",
            "company_name",
            "intent",
            "urgency",
            "budget",
            "confidence_score",
            "routing_reason",
            "created_at",
        ]
    )

    def safe_csv_value(value: object) -> object:
        if value is None:
            return ""

        text = str(value)

        if text.startswith(("=", "+", "-", "@")):
            return f"'{text}"

        return text

    for lead in leads:
        writer.writerow(
            [
                lead.id,
                lead.source,
                lead.status.value,
                safe_csv_value(lead.contact_name),
                safe_csv_value(lead.email),
                safe_csv_value(lead.company_name),
                lead.intent.value,
                lead.urgency.value,
                safe_csv_value(lead.budget),
                lead.confidence_score,
                safe_csv_value(lead.routing_reason),
                lead.created_at.isoformat(),
            ]
        )

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition": (
                "attachment; filename=lead-export.csv"
            )
        },
    )


@router.get("", response_model=list[LeadListItem])
def list_leads(
    status_filter: LeadStatus | None = Query(
        default=None,
        alias="status",
    ),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[LeadListItem]:
    query = (
        select(Lead)
        .order_by(Lead.created_at.desc())
        .offset(offset)
        .limit(limit)
    )

    if status_filter:
        query = query.where(Lead.status == status_filter)

    leads = list(db.scalars(query))

    return [lead_to_list_item(lead) for lead in leads]


@router.get("/{lead_id}", response_model=LeadDetailResponse)
def get_lead(
    lead_id: UUID,
    db: Session = Depends(get_db),
) -> LeadDetailResponse:
    lead = get_lead_or_404(
        db=db,
        lead_id=lead_id,
        include_trace=True,
    )

    return lead_to_detail_response(lead)


@router.patch("/{lead_id}", response_model=LeadDetailResponse)
def update_lead(
    lead_id: UUID,
    payload: LeadUpdateRequest,
    db: Session = Depends(get_db),
) -> LeadDetailResponse:
    lead = get_lead_or_404(
        db=db,
        lead_id=lead_id,
        include_trace=True,
    )

    if lead.status != LeadStatus.NEEDS_REVIEW:
        raise HTTPException(
            status_code=409,
            detail="Only NEEDS_REVIEW leads can be edited.",
        )

    updates = payload.model_dump(exclude_unset=True)

    current_data = lead_to_extracted_schema(lead).model_dump()
    current_data.update(updates)

    from app.schemas.lead import ExtractedLead

    validated = ExtractedLead.model_validate(current_data)

    lead.contact_name = validated.contact_name
    lead.email = validated.email
    lead.company_name = validated.company_name
    lead.company_domain = validated.company_domain
    lead.intent = validated.intent
    lead.urgency = validated.urgency
    lead.budget = validated.budget
    lead.summary = validated.summary
    lead.confidence_score = validated.confidence_score
    lead.missing_fields = validated.missing_fields

    record_audit_event(
        db=db,
        lead_id=lead.id,
        event_type="LEAD_EDITED",
        message="A reviewer edited the extracted lead fields.",
        event_data={"updated_fields": list(updates)},
    )

    db.commit()
    db.refresh(lead)

    return lead_to_detail_response(lead)


@router.post("/{lead_id}/approve", response_model=LeadDetailResponse)
async def approve_lead(
    lead_id: UUID,
    payload: ReviewActionRequest,
    db: Session = Depends(get_db),
) -> LeadDetailResponse:
    lead = get_lead_or_404(
        db=db,
        lead_id=lead_id,
        include_trace=True,
    )

    if lead.status != LeadStatus.NEEDS_REVIEW:
        raise HTTPException(
            status_code=409,
            detail="Only NEEDS_REVIEW leads can be approved.",
        )

    lead.status = LeadStatus.APPROVED
    lead.routing_reason = (
        f"{lead.routing_reason or ''} Manually approved by reviewer."
    ).strip()

    record_audit_event(
        db=db,
        lead_id=lead.id,
        event_type="MANUALLY_APPROVED",
        message="Lead was manually approved by a reviewer.",
        event_data={"notes": payload.notes},
    )

    try:
        await send_lead_webhook(
            db=db,
            lead=lead,
            trigger="MANUALLY_APPROVED",
        )
    except ValueError as error:
        record_audit_event(
            db=db,
            lead_id=lead.id,
            event_type="WEBHOOK_FAILED",
            message="Webhook was not sent because its destination is unsafe.",
            event_data={"error": str(error)},
        )

    db.commit()
    db.refresh(lead)

    return lead_to_detail_response(lead)


@router.post("/{lead_id}/reject", response_model=LeadDetailResponse)
def reject_lead(
    lead_id: UUID,
    payload: ReviewActionRequest,
    db: Session = Depends(get_db),
) -> LeadDetailResponse:
    lead = get_lead_or_404(
        db=db,
        lead_id=lead_id,
        include_trace=True,
    )

    if lead.status != LeadStatus.NEEDS_REVIEW:
        raise HTTPException(
            status_code=409,
            detail="Only NEEDS_REVIEW leads can be rejected.",
        )

    lead.status = LeadStatus.REJECTED
    lead.routing_reason = (
        f"{lead.routing_reason or ''} Manually rejected by reviewer."
    ).strip()

    record_audit_event(
        db=db,
        lead_id=lead.id,
        event_type="MANUALLY_REJECTED",
        message="Lead was manually rejected by a reviewer.",
        event_data={"notes": payload.notes},
    )

    db.commit()
    db.refresh(lead)

    return lead_to_detail_response(lead)


@router.post(
    "/{lead_id}/retry-webhook",
    response_model=LeadDetailResponse,
)
async def retry_webhook(
    lead_id: UUID,
    db: Session = Depends(get_db),
) -> LeadDetailResponse:
    lead = get_lead_or_404(
        db=db,
        lead_id=lead_id,
        include_trace=True,
    )

    try:
        await send_lead_webhook(
            db=db,
            lead=lead,
            trigger="MANUAL_RETRY",
        )
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    db.commit()
    db.refresh(lead)

    return lead_to_detail_response(lead)
