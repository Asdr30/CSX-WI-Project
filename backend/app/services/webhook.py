from __future__ import annotations

from urllib.parse import urlparse

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.app_setting import AppSetting
from app.models.lead import Lead
from app.models.webhook_delivery import (
    WebhookDelivery,
    WebhookDeliveryStatus,
)
from app.services.audit import record_audit_event
from app.services.enrichment import is_safe_public_hostname


WEBHOOK_SETTING_KEY = "outbound_webhook_url"


def get_outbound_webhook_url(db: Session) -> str | None:
    return db.scalar(
        select(AppSetting.value).where(
            AppSetting.key == WEBHOOK_SETTING_KEY
        )
    )


def build_webhook_payload(lead: Lead) -> dict:
    return {
        "lead_id": str(lead.id),
        "status": lead.status.value,
        "extracted": {
            "contact_name": lead.contact_name,
            "email": lead.email,
            "company_name": lead.company_name,
            "company_domain": lead.company_domain,
            "intent": lead.intent.value,
            "urgency": lead.urgency.value,
            "budget": lead.budget,
            "summary": lead.summary,
            "confidence_score": lead.confidence_score,
            "missing_fields": lead.missing_fields,
        },
        "enrichment": lead.enrichment_data,
        "routing_reason": lead.routing_reason,
    }


async def send_lead_webhook(
    db: Session,
    lead: Lead,
    trigger: str,
) -> WebhookDelivery | None:
    """
    Send a structured lead to the configured outbound webhook.

    Every attempt is stored. This function does not commit; its caller owns
    the database transaction.
    """

    destination_url = get_outbound_webhook_url(db)

    if not destination_url:
        record_audit_event(
            db=db,
            lead_id=lead.id,
            event_type="WEBHOOK_SKIPPED",
            message="Webhook delivery skipped because no destination URL is configured.",
        )
        return None

    parsed_url = urlparse(destination_url)

    if (
        parsed_url.scheme != "https"
        or not parsed_url.hostname
        or parsed_url.username
        or parsed_url.password
    ):
        raise ValueError(
            "Outbound webhook URL must be a valid HTTPS URL without credentials."
        )

    if not await is_safe_public_hostname(parsed_url.hostname):
        raise ValueError(
            "Outbound webhook URL must point to a safe public hostname."
        )

    payload = build_webhook_payload(lead)

    delivery = WebhookDelivery(
        lead_id=lead.id,
        destination_url=destination_url,
        trigger=trigger,
        delivery_status=WebhookDeliveryStatus.PENDING,
        request_payload=payload,
    )

    db.add(delivery)
    db.flush()

    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(10.0),
            follow_redirects=False,
        ) as client:
            response = await client.post(
                destination_url,
                json=payload,
            )

        delivery.response_status_code = response.status_code
        delivery.response_body = response.text[:2000]

        if 200 <= response.status_code < 300:
            delivery.delivery_status = WebhookDeliveryStatus.SUCCESS

            record_audit_event(
                db=db,
                lead_id=lead.id,
                event_type="WEBHOOK_DELIVERED",
                message="Outbound webhook delivery succeeded.",
                event_data={
                    "delivery_id": str(delivery.id),
                    "status_code": response.status_code,
                    "trigger": trigger,
                },
            )
        else:
            delivery.delivery_status = WebhookDeliveryStatus.FAILED
            delivery.error_message = (
                f"Webhook returned HTTP {response.status_code}."
            )

            record_audit_event(
                db=db,
                lead_id=lead.id,
                event_type="WEBHOOK_FAILED",
                message="Outbound webhook delivery returned a non-success status.",
                event_data={
                    "delivery_id": str(delivery.id),
                    "status_code": response.status_code,
                    "trigger": trigger,
                },
            )

    except httpx.HTTPError as error:
        delivery.delivery_status = WebhookDeliveryStatus.FAILED
        delivery.error_message = str(error)

        record_audit_event(
            db=db,
            lead_id=lead.id,
            event_type="WEBHOOK_FAILED",
            message="Outbound webhook delivery failed due to a network error.",
            event_data={
                "delivery_id": str(delivery.id),
                "error": str(error),
                "trigger": trigger,
            },
        )

    db.flush()
    return delivery