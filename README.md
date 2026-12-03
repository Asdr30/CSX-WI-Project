# Messy Lead Intake & Triage Pipeline

A full-stack lead-triage application that accepts messy inbound text, extracts structured lead data with Gemini, enriches it using live DNS and website checks, routes it using deterministic rules, and records a complete audit trace.

## Live links

- **Application:** https://csx-wi-project.vercel.app/
- **API base URL:** https://csx-wi-project-1.onrender.com/
- **Interactive API documentation:** https://csx-wi-project-1.onrender.com/docs
- **Live ingestion endpoint:** `POST https://csx-wi-project-1.onrender.com/api/ingest`

## Features

- Ingest leads through the dashboard form, CSV upload, or the public REST API.
- Extract name, email, company, domain, intent, urgency, budget, summary, confidence, and missing fields from unstructured text.
- Validate LLM output with Pydantic before it is used by the pipeline.
- Perform live enrichment: DNS/MX lookup, free-email detection, website reachability, HTTP status, and page title.
- Apply deterministic backend routing to `AUTO_QUALIFIED`, `NEEDS_REVIEW`, or `REJECTED`.
- Persist leads, audit events, webhook deliveries, and application settings in PostgreSQL.
- Review, approve, reject, and inspect the complete pipeline trace for every lead.
- Send structured outbound webhooks for auto-qualified and manually approved leads, with delivery logs and retry support.
- Upload up to 50 CSV rows with controlled concurrency, row-level failures, duplicate reporting, and CSV export.

## Architecture

```text
Next.js dashboard
        |
        v
FastAPI API  ---> Gemini API (structured extraction)
        |       ---> DNS + website enrichment
        |       ---> outbound webhook destination
        v
Supabase PostgreSQL
```

## Working live `curl` request

This command submits a lead to the deployed `POST /api/ingest` endpoint:

```bash
curl -X POST "https://csx-wi-project-1.onrender.com/api/ingest" \
  -H "Content-Type: application/json" \
  -d '{
    "source": "email",
    "raw_text": "Hi, I am Neha from FreightPulse. We need help automating WhatsApp orders before Q1. Reach me at neha@freightpulse.com."
  }'
```

On Windows PowerShell, use `curl.exe` instead of `curl`:

```powershell
curl.exe -X POST "https://csx-wi-project-1.onrender.com/api/ingest" `
  -H "Content-Type: application/json" `
  -d '{"source":"email","raw_text":"Hi, I am Neha from FreightPulse. We need help automating WhatsApp orders before Q1. Reach me at neha@freightpulse.com."}'
```

## Routing rules

| Status | Deterministic backend rule |
| --- | --- |
| `AUTO_QUALIFIED` | Sales or partnership intent, confidence at least `0.75`, a contact email, and a verified business email domain or live company website. |
| `NEEDS_REVIEW` | Support request, missing email, free email domain, low confidence, incomplete qualification signals, or LLM extraction failure. |
| `REJECTED` | Spam intent, obvious spam/gibberish, or no actionable business request. |

The LLM extracts facts and supplies a confidence score; it does **not** make the final routing decision.

## CSV upload format

Upload a UTF-8 CSV with the following headers:

```csv
source,raw_text,external_id
email,"Hi, I am Maya from Northstar Labs. Reach me at maya@northstar.example.",csv-001
```

- Required columns: `source`, `raw_text`
- Optional column: `external_id`
- Maximum: 50 rows and 1 MB per upload
- The batch runs at most 3 rows concurrently, with a 0.5-second gap between new row starts.
- One malformed row is returned as a row-level failure and does not stop the rest of the batch.

## API overview

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/api/ingest` | Public structured lead ingestion endpoint. |
| `POST` | `/api/leads` | Create a lead from the dashboard. |
| `POST` | `/api/leads/bulk` | Upload and process a CSV batch. |
| `GET` | `/api/leads` | List leads, optionally filtered by status. |
| `GET` | `/api/leads/{lead_id}` | Retrieve a lead with audit trace and webhook deliveries. |
| `PATCH` | `/api/leads/{lead_id}` | Edit extracted fields on a `NEEDS_REVIEW` lead. |
| `POST` | `/api/leads/{lead_id}/approve` | Manually approve a lead and trigger its webhook. |
| `POST` | `/api/leads/{lead_id}/reject` | Reject a review lead. |
| `POST` | `/api/leads/{lead_id}/retry-webhook` | Retry an outbound webhook delivery. |
| `GET` | `/api/leads/export.csv` | Export the active status-filtered view as CSV. |
| `GET`, `PUT` | `/api/settings/webhook` | Read or configure the outbound webhook destination. |

## Local setup

### Prerequisites

- Python 3.12+
- Node.js 20+
- PostgreSQL or a Supabase PostgreSQL project
- Gemini API key

### Backend

```bash
cd backend
pip install -r requirements.txt
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
```

Create `backend/.env`:

```env
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:PORT/DATABASE
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Create `frontend/.env.local`:

```env
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000
```

Open `http://127.0.0.1:3000`.

## Deployment

- **Frontend:** Vercel
- **Backend:** Render
- **Database:** Supabase PostgreSQL

The deployed frontend uses `NEXT_PUBLIC_API_BASE_URL=https://csx-wi-project-1.onrender.com`. The FastAPI CORS allowlist includes the deployed Vercel domain and local development origins.

## Security and reliability notes

- API keys and database credentials are environment variables; they are not committed to Git.
- Pydantic rejects unexpected request fields and validates input size and supported lead sources.
- Website and webhook targets are checked for safe public hostnames to reduce SSRF risk.
- Outbound webhooks must use HTTPS and cannot include URL credentials.
- CSV exports neutralize spreadsheet-formula prefixes.
- Raw lead text is stored before LLM extraction. If Gemini is unavailable, the lead is retained as `NEEDS_REVIEW` with the provider error in its audit trace.

## Project structure

```text
backend/
  app/
    api/          # FastAPI routes
    db/           # SQLAlchemy database setup
    models/       # PostgreSQL models
    schemas/      # Pydantic validation and API contracts
    services/     # extraction, enrichment, routing, CSV, webhook, audit
  alembic/        # database migrations
frontend/
  src/
    app/          # Next.js app entry and styles
    components/   # dashboard UI components
    lib/          # API client and shared types
```

## Design decisions

See [DECISIONS.md](./DECISIONS.md) for the choices around CSV concurrency, deduplication, LLM failure recovery, and API hardening.

## Verification

```bash
# Backend syntax verification
cd backend
python -m compileall -q app

# Frontend production build
cd ../frontend
npm run build
```
