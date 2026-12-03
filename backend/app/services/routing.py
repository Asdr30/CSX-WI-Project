from __future__ import annotations

import re
from dataclasses import dataclass

from app.models.lead import LeadStatus
from app.schemas.enrichment import EnrichmentResult
from app.schemas.lead import ExtractedLead


@dataclass(frozen=True)
class RoutingDecision:
    status: LeadStatus
    reason: str


SPAM_MARKERS = {
    "buy cheap followers",
    "free followers",
    "click here now",
    "crypto giveaway",
    "you won",
    "limited time offer",
    "make money fast",
}


BUSINESS_REQUEST_MARKERS = {
    "automation",
    "automate",
    "demo",
    "pricing",
    "quote",
    "budget",
    "integrate",
    "integration",
    "workflow",
    "software",
    "service",
    "help",
    "support",
    "partnership",
    "purchase",
    "buy",
    "need",
    "looking for",
}


def _is_gibberish_or_obvious_spam(raw_text: str) -> bool:
    normalized_text = raw_text.strip().lower()
    words = re.findall(r"[a-zA-Z0-9]+", normalized_text)

    if len(words) < 3:
        return True

    if any(marker in normalized_text for marker in SPAM_MARKERS):
        return True

    letters = [character for character in normalized_text if character.isalpha()]

    if len(letters) < 5:
        return True

    # Example: "aaaaaaaaaaaa" or "!!!!!!!!!"
    if len(set(letters)) <= 1:
        return True

    return False


def _has_actionable_business_request(
    extracted: ExtractedLead,
    raw_text: str,
) -> bool:
    if extracted.intent in {
        "SALES",
        "PARTNERSHIP",
        "SUPPORT",
    }:
        return True

    normalized_text = raw_text.lower()

    return any(
        marker in normalized_text
        for marker in BUSINESS_REQUEST_MARKERS
    )


def route_lead(
    extracted: ExtractedLead,
    enrichment: EnrichmentResult,
    raw_text: str,
    force_needs_review: bool = False,
) -> RoutingDecision:
    """
    Determine the final status using backend rules only.

    force_needs_review=True is used when Gemini extraction fails or returns
    invalid data. The lead is retained instead of being dropped.
    """

    if extracted.intent == "SPAM":
        return RoutingDecision(
            status=LeadStatus.REJECTED,
            reason="Rejected because the extracted intent is SPAM.",
        )

    if _is_gibberish_or_obvious_spam(raw_text):
        return RoutingDecision(
            status=LeadStatus.REJECTED,
            reason="Rejected because the input appears to be gibberish or obvious spam.",
        )

    if not _has_actionable_business_request(extracted, raw_text):
        return RoutingDecision(
            status=LeadStatus.REJECTED,
            reason="Rejected because no actionable business request was found.",
        )

    if force_needs_review:
        return RoutingDecision(
            status=LeadStatus.NEEDS_REVIEW,
            reason="Needs review because structured extraction was unavailable or invalid.",
        )

    has_contact_email = bool(extracted.email)

    verified_business_signal = (
        has_contact_email
        and enrichment.domain_valid
        and not enrichment.is_free_email
    ) or enrichment.website_live

    if (
        extracted.intent in {"SALES", "PARTNERSHIP"}
        and extracted.confidence_score >= 0.75
        and has_contact_email
        and verified_business_signal
    ):
        return RoutingDecision(
            status=LeadStatus.AUTO_QUALIFIED,
            reason=(
                "Auto-qualified: sales or partnership intent, confidence score "
                "at least 0.75, contact email present, and a verified business "
                "email domain or live company website."
            ),
        )

    if extracted.intent == "SUPPORT":
        return RoutingDecision(
            status=LeadStatus.NEEDS_REVIEW,
            reason="Needs review because support requests require human handling.",
        )

    if not has_contact_email:
        return RoutingDecision(
            status=LeadStatus.NEEDS_REVIEW,
            reason="Needs review because no contact email is available.",
        )

    if enrichment.is_free_email:
        return RoutingDecision(
            status=LeadStatus.NEEDS_REVIEW,
            reason="Needs review because the lead uses a free/personal email domain.",
        )

    if extracted.confidence_score < 0.75:
        return RoutingDecision(
            status=LeadStatus.NEEDS_REVIEW,
            reason="Needs review because the extraction confidence score is below 0.75.",
        )

    return RoutingDecision(
        status=LeadStatus.NEEDS_REVIEW,
        reason="Needs review because the lead did not meet every auto-qualification rule.",
    )