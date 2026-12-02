from __future__ import annotations

import asyncio

from google import genai
from google.genai import types

from app.config import settings
from app.schemas.lead import ExtractedLead


class LLMExtractionError(RuntimeError):
    """Raised when Gemini cannot return a valid extracted lead."""


SYSTEM_PROMPT = """
You extract structured B2B lead data from messy inbound text.

Return only facts directly supported by the input.
Never invent a contact name, email, company, company domain, budget, or urgency.

Rules:
- Use null for every missing nullable field.
- List every null nullable field in missing_fields.
- intent must be one of: SALES, PARTNERSHIP, SUPPORT, SPAM, UNKNOWN.
- urgency must be one of: HIGH, MEDIUM, LOW.
- confidence_score must be between 0 and 1.
- summary must be short and factual.
- Do not decide the final lead status. The backend does that.
"""


def _extract_with_gemini(raw_text: str) -> ExtractedLead:
    client = genai.Client(
        api_key=settings.gemini_api_key.get_secret_value(),
    )

    response = client.models.generate_content(
        model=settings.gemini_model,
        contents=f"{SYSTEM_PROMPT}\n\nLead text:\n{raw_text}",
        config=types.GenerateContentConfig(
            temperature=0,
            response_mime_type="application/json",
            response_json_schema=ExtractedLead.model_json_schema(),
        ),
    )

    if not response.text:
        raise LLMExtractionError("Gemini returned an empty response.")

    return ExtractedLead.model_validate_json(response.text)


async def extract_lead(raw_text: str) -> ExtractedLead:
    """Extract and validate lead data, retrying once if Gemini fails."""

    last_error: Exception | None = None

    for attempt in range(settings.llm_max_retries + 1):
        try:
            return await asyncio.wait_for(
                asyncio.to_thread(_extract_with_gemini, raw_text),
                timeout=settings.llm_timeout_seconds,
            )

        except Exception as error:
            last_error = error

            if attempt < settings.llm_max_retries:
                await asyncio.sleep(1)

    raise LLMExtractionError(
        "Gemini extraction failed after retry. "
        f"Last error: {last_error}"
    )