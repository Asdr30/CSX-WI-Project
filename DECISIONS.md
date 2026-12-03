# Design Decisions

Lead comes in
A visitor enters messy text in the form, uploads many leads in a CSV, or an external system sends JSON to POST /api/ingest.


Backend validates it


Initial database record is created
The app stores the original text and source with status PROCESSING. This ensures a failure later does not silently lose the lead.

Gemini Flash extracts clean data
Gemini reads the messy text and returns fields such as name, email, company, intent, urgency, budget, summary, missing fields, and confidence score.

Even after structured output from LLM, Pydantic checks every field. If Gemini returns invalid JSON, unexpected values, or times out, the lead is retained and safely sent to NEEDS_REVIEW.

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

## 1. Batch CSV Concurrency and Rate Limits

CSV uploads are processed row-by-row with a small concurrency limit of **3 simultaneous leads**. Each lead may make an LLM request, a DNS lookup, and a website request; limiting concurrency prevents a 50-row upload from overwhelming Gemini or external DNS/website servers.

Each external call uses:
- Short timeout
- Retry with exponential backoff for temporary provider errors
- A maximum retry count
- Per-row error handling

A failure in one CSV row must not stop the remaining rows. Every row returns its own result: created lead ID and status on success, or an error message on failure. Successful rows are persisted immediately, so partial progress is never lost.

The UI should show a summary such as: `42 processed, 6 failed, 2 duplicates`, with per-row errors available for review.

## 2. Deduplication Strategy

The system generates a fingerprint for every incoming lead:

```text
SHA-256(normalized source + normalized raw_text)
```

Normalization includes trimming whitespace, converting repeated spaces to one space, and lowercasing values where appropriate.

If the same fingerprint already exists:
- The pipeline does not call the LLM or enrichment services again.
- It returns the existing lead ID and current status.
- It records a `DUPLICATE_SUBMISSION` audit event with a timestamp and source.

If an `external_id` is supplied by a CSV or webhook, the pair `(source, external_id)` is also treated as unique.

This avoids duplicate cost and duplicate records while still allowing different messages from the same contact to be treated as separate leads.

## 3. LLM Reliability

The raw input is stored before calling the LLM, ensuring that no lead is lost if Gemini fails.

The extraction flow is:
1. Ask Gemini for structured JSON.
2. Validate the response with Pydantic.
3. If the model returns malformed JSON, missing required structure, or times out, retry up to two times with exponential backoff.
4. If extraction still fails, save the lead with `NEEDS_REVIEW` status.
5. Store the full error and failed LLM response in the audit trace.

Missing business fields such as budget, company name, or urgency do not count as technical failures. They are represented with `null`, `UNKNOWN`, or `missing_fields`, allowing the pipeline to continue safely.

This means the application never drops a submitted lead because the LLM provider is temporarily unavailable.

## 4. API Security and Input Hardening

Secrets such as `GEMINI_API_KEY` and `DATABASE_URL` are stored only in environment variables. They are never committed to Git or exposed through `NEXT_PUBLIC_` frontend variables.

All API input is validated using Pydantic:
- `source` is restricted to supported values.
- Raw text has a maximum length.
- CSV files have a maximum file size and row count.
- CSV headers are validated before processing.
- Invalid rows are rejected individually without crashing the batch.
- API endpoints are rate-limited in production.

For website enrichment, the backend does not trust a submitted URL directly. It validates the extracted domain, allows only HTTP/HTTPS, blocks localhost, private IP ranges, link-local addresses, and internal network targets, and validates redirect destinations before requesting them. Requests use short timeouts and no credentials.

For outbound webhooks, production deployments should allow HTTPS destinations only and should reject private or internal addresses. This protects the server from SSRF-style attacks.

Production CORS is limited to the deployed frontend domain instead of allowing every website.