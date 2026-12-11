# Industrial AI MailDesk

**Industrial AI MailDesk** is a production-oriented, multi-tenant B2B email management and automation platform built for import/export companies, industrial suppliers, copper wire manufacturers, networking equipment distributors, and electrical product suppliers.

It connects official company mailboxes over IMAP/SMTP, ingests incoming enquiries idempotently, classifies products and business intent using OpenRouter LLMs with strict Pydantic JSON validation, dispatches personalized acknowledgement emails, extracts quotation requirements, and equips sales and support teams with a centralized enterprise inbox, customer CRM, quotation workflow, and real-time analytics.

---

## Core Capabilities

- **Email Integration & Provider Adapters**: Gmail, Microsoft 365 (including XOAUTH2), and custom IMAP/SMTP domains with live connection testing, encrypted credentials at rest (Fernet), and incremental UID-based synchronization.
- **Background Email Monitoring**: Celery + Redis task queues and a persistent IMAP monitor daemon (`app.workers.imap_monitor`) with processing locks, idempotent `(email_account_id, message_id)` deduplication, and exponential backoff retries.
- **OpenRouter AI Classification & Extraction**: Configurable per-company model, temperature, confidence threshold, prompt-injection isolation, controlled JSON repair retries, and graceful fallback so no incoming email is ever lost.
- **Automatic Customer Acknowledgements**: PTC Trade System style default & category-specific templates with strict safeguards (skips spam, bounces, auto-replies, internal messages, and duplicates; never promises pricing or availability; uses `In-Reply-To` and `References`).
- **AI Reply Assistant**: Draft generation, regeneration, shortening, and professional tone refinement grounded in verified `product_catalog` data and conversation history—requiring explicit employee approval before sending.
- **Quotation Request Workflow**: Automatic extraction of RFQ quantities, specs, and delivery locations into a dedicated Quotation workspace where employees enter verified pricing and commercial terms before generating and sending quotes.
- **Security & Multi-Tenancy**: Supabase Auth + Row Level Security (RLS) SQL migrations, backend RBAC (`owner`, `admin`, `manager`, `employee`), HTML XSS sanitization (`nh3`), encrypted secrets, rate limiting, and audit logging.

---

## Project Structure

```text
├── backend/
│   ├── app/
│   │   ├── api/              # FastAPI REST routers
│   │   ├── automation/       # Acknowledgement & ingestion pipeline
│   │   ├── core/             # Config, security, DB, RBAC deps, rate limiting
│   │   ├── integrations/     # IMAP/SMTP adapters, MIME parser, storage, OpenRouter AI
│   │   ├── models/           # SQLAlchemy 2.0 ORM models (20 tables)
│   │   ├── schemas/          # Strict Pydantic request/response schemas
│   │   ├── services/         # Company default seeding
│   │   ├── workers/          # Celery tasks & IMAP polling monitor
│   │   ├── main.py           # FastAPI application entrypoint
│   │   └── seed_demo.py      # Explicit development-only sample dataset CLI
│   └── requirements.txt
├── database/
│   ├── migrations/           # PostgreSQL + Supabase RLS SQL migrations
│   └── seed/                 # Default seed & clearly marked demo catalog SQL
├── docs/
│   ├── architecture.md
│   ├── setup.md
│   ├── api.md
│   └── deployment.md
├── frontend/                 # React 18 + Vite + TypeScript + Tailwind + Recharts
├── tests/
│   └── backend/              # Pytest acceptance & security suites
├── .env.example
├── render.yaml
└── vercel.json
```

---

## Quick Start (Local Development)

See [docs/setup.md](docs/setup.md) for full details.

1. **Backend**:
   ```bash
   cd backend
   .venv\Scripts\activate  # or source .venv/bin/activate
   pip install -r requirements.txt
   python -m app.seed_demo  # optional dev-only sample dataset
   uvicorn app.main:app --reload --port 8000
   ```
2. **Frontend**:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
3. Open `http://localhost:5173`. FastAPI Swagger docs are at `http://localhost:8000/api/docs`.
