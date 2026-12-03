│
├── README.md
├── DECISIONS.md
├── .gitignore
├── .env.example
├── docker-compose.yml
│
├── backend/
│   ├── requirements.txt
│   ├── alembic.ini
│   │
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   ├── config.py
│   │   │
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── leads.py
│   │   │   ├── ingest.py
│   │   │   ├── settings.py
│   │   │   └── health.py
│   │   │
│   │   ├── db/
│   │   │   ├── __init__.py
│   │   │   ├── database.py
│   │   │   └── base.py 
│   │   │
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── lead.py
│   │   │   ├── lead_event.py
│   │   │   ├── webhook_delivery.py
│   │   │   └── app_setting.py
│   │   │
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── lead.py
│   │   │   ├── ingest.py
│   │   │   ├── enrichment.py
│   │   │   └── settings.py
│   │   │
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── pipeline.py
│   │   │   ├── llm_extractor.py
│   │   │   ├── enrichment.py
│   │   │   ├── routing.py
│   │   │   ├── webhook.py
│   │   │   ├── csv_processor.py
│   │   │   └── audit.py
│   │   │
│   │   └── utils/
│   │       ├── __init__.py
│   │       ├── security.py
│   │       ├── deduplication.py
│   │       └── constants.py
│   │
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/
│   │       └── .gitkeep
│   │
│   └── tests/
│       ├── test_routing.py
│       ├── test_ingest.py
│       └── test_enrichment.py



api has been made 
GET   /api/health
POST  /api/ingest
POST  /api/leads
POST  /api/leads/bulk
GET   /api/leads
GET   /api/leads/{lead_id}
PATCH /api/leads/{lead_id}
POST  /api/leads/{lead_id}/approve
POST  /api/leads/{lead_id}/reject
POST  /api/leads/{lead_id}/retry-webhook
GET   /api/leads/export.csv
GET   /api/settings/webhook
PUT   /api/settings/webhook