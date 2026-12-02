# CSX-WI-Project
Assignment Project from Chi SquareX


## Planned stack

- Frontend: Next.js, TypeScript, Tailwind CSS
- Backend: FastAPI, Python
- Database: PostgreSQL
- LLM: Gemini Flash


## workflow

Lead comes in
A visitor enters messy text in the form, uploads many leads in a CSV, or an external system sends JSON to POST /api/ingest.

Backend validates it
FastAPI checks that raw_text exists and is non-empty. Invalid webhook input immediately gets a 400 error.

Initial database record is created
The app stores the original text and source with status PROCESSING. This ensures a failure later does not silently lose the lead.

Using Geminin flash's API key
Gemini Flash extracts clean data
Gemini reads the messy text and returns fields such as name, email, company, intent, urgency, budget, summary, missing fields, and confidence score.

Code validates Gemini’s response
Pydantic checks every field. If Gemini returns invalid JSON, unexpected values, or times out, the lead is retained and safely sent to NEEDS_REVIEW.

The backend performs real enrichment
It checks:
- whether the email/company domain has DNS/MX records;
- whether the email is a free provider such as Gmail;
- whether the company website responds;
- website HTTP status code and title when available.

Hardcoded routing decides the status
Python logic—not LLM—decides:
- REJECTED: spam, irrelevant, or no real business request;
- AUTO_QUALIFIED: sales/partnership, confidence at least 0.75, contact information, and a verified business signal;
- NEEDS_REVIEW: everything else.

Everything is saved and displayed
PostgreSQL stores the final result and audit events. The dashboard shows it in the relevant status filter.

Webhook delivery happens when appropriate
Auto-qualified leads are sent to the configured outbound webhook. A reviewer can approve a NEEDS_REVIEW lead, which changes it to APPROVED and sends it too. Failed deliveries remain visible and can be retried