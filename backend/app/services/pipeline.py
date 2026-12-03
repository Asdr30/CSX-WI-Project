from __future__ import annotations

import hashlib

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.lead import Lead, LeadStatus
from app.schemas.enrichment import EnrichmentResult
from app.schemas.ingest import (
    IngestRequest,
    IngestResponse,
    IngestResponseStatus,
)
from app.schemas.lead import ExtractedLead
from app.services.audit import record_audit_event
from app.services.enrichment import enrich_lead
from app.services.llm_extractor import LLMExtractionError, extract_lead
from app.services.routing import route_lead
from app.services.webhook import send_lead_webhook


def create_dedupe_fingerprint(source: str, raw_text: str) -> str:
    normalized_text = " ".join(raw_text.lower().split())
    value = f"{source.lower()}:{normalized_text}"

    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def create_extraction_fallback() -> ExtractedLead:
    return ExtractedLead(
        contact_name=None,
        email=None,
        company_name=None,
        company_domain=None,
        intent="UNKNOWN",
        urgency="LOW",
        budget=None,
        summary="Automated extraction was unavailable and requires human review.",
        confidence_score=0.0,
        missing_fields=[
            "contact_name",
            "email",
            "company_name",
            "company_domain",
            "budget",
        ],
    )


def lead_to_extracted_schema(lead: Lead) -> ExtractedLead:
    return ExtractedLead(
        contact_name=lead.contact_name,
        email=lead.email,
        company_name=lead.company_name,
        company_domain=lead.company_domain,
        intent=lead.intent,
        urgency=lead.urgency,
        budget=lead.budget,
        summary=lead.summary or "No summary available.",
        confidence_score=lead.confidence_score,
        missing_fields=lead.missing_fields or [],
    )


def lead_to_ingest_response(lead: Lead) -> IngestResponse:
    if lead.status in {
        LeadStatus.AUTO_QUALIFIED,
        LeadStatus.APPROVED,
    }:
        response_status = IngestResponseStatus.AUTO_QUALIFIED
    elif lead.status == LeadStatus.REJECTED:
        response_status = IngestResponseStatus.REJECTED
    else:
        response_status = IngestResponseStatus.NEEDS_REVIEW

    return IngestResponse(
        lead_id=lead.id,
        status=response_status,
        extracted=lead_to_extracted_schema(lead),
        enrichment=EnrichmentResult.model_validate(
            lead.enrichment_data or {}
        ),
        routing_reason=lead.routing_reason
        or "Lead requires human review.",
    )


async def process_lead(
    db: Session,
    request: IngestRequest,
) -> Lead:
    """
    Run the complete lead pipeline and return the saved PostgreSQL lead.
    """

    source = request.source.value
    fingerprint = create_dedupe_fingerprint(source, request.raw_text)

    existing_lead = db.scalar(
        select(Lead)
        .where(Lead.dedupe_fingerprint == fingerprint)
        .order_by(Lead.created_at.desc())
    )

    if existing_lead:
        existing_lead.is_duplicate = True

        record_audit_event(
            db=db,
            lead_id=existing_lead.id,
            event_type="DUPLICATE_RECEIVED",
            message="An identical lead submission was received.",
            event_data={
                "source": source,
                "external_id": request.external_id,
            },
        )
        db.commit()
        db.refresh(existing_lead)
        return existing_lead

    lead = Lead(
        source=source,
        external_id=request.external_id,
        raw_text=request.raw_text,
        status=LeadStatus.PROCESSING,
        dedupe_fingerprint=fingerprint,
    )

    db.add(lead)
    db.flush()

    record_audit_event(
        db=db,
        lead_id=lead.id,
        event_type="LEAD_RECEIVED",
        message="Lead was accepted and entered the processing pipeline.",
        event_data={
            "source": source,
            "external_id": request.external_id,
        },
    )

    db.commit()
    db.refresh(lead)

    extraction_failed = False

    try:
        extracted = await extract_lead(lead.raw_text)

        record_audit_event(
            db=db,
            lead_id=lead.id,
            event_type="LLM_EXTRACTION_SUCCEEDED",
            message="Gemini returned a schema-valid structured extraction.",
            event_data={
                "confidence_score": extracted.confidence_score,
                "intent": extracted.intent.value,
            },
        )

    except LLMExtractionError as error:
        extraction_failed = True
        extracted = create_extraction_fallback()
        lead.processing_error = str(error)

        record_audit_event(
            db=db,
            lead_id=lead.id,
            event_type="LLM_EXTRACTION_FAILED",
            message="Gemini extraction failed; lead was retained for human review.",
            event_data={"error": str(error)},
        )

    lead.contact_name = extracted.contact_name
    lead.email = extracted.email
    lead.company_name = extracted.company_name
    lead.company_domain = extracted.company_domain
    lead.intent = extracted.intent
    lead.urgency = extracted.urgency
    lead.budget = extracted.budget
    lead.summary = extracted.summary
    lead.confidence_score = extracted.confidence_score
    lead.missing_fields = extracted.missing_fields

    try:
        enrichment = await enrich_lead(extracted)

    except Exception as error:
        enrichment = EnrichmentResult(
            enrichment_errors=[
                f"Unexpected enrichment failure: {error}",
            ]
        )

    lead.enrichment_data = enrichment.model_dump(mode="json")

    record_audit_event(
        db=db,
        lead_id=lead.id,
        event_type="ENRICHMENT_COMPLETED",
        message="Live DNS and website enrichment completed.",
        event_data=lead.enrichment_data,
    )

    decision = route_lead(
        extracted=extracted,
        enrichment=enrichment,
        raw_text=lead.raw_text,
        force_needs_review=extraction_failed,
    )

    lead.status = decision.status
    lead.routing_reason = decision.reason

    record_audit_event(
        db=db,
        lead_id=lead.id,
        event_type="ROUTING_DECIDED",
        message="Deterministic backend routing completed.",
        event_data={
            "status": decision.status.value,
            "reason": decision.reason,
        },
    )

    if lead.status == LeadStatus.AUTO_QUALIFIED:
        await send_lead_webhook(
            db=db,
            lead=lead,
            trigger="AUTO_QUALIFIED",
        )

    db.commit()
    db.refresh(lead)

    return lead
