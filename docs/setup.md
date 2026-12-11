# Setup Guide (Environment, Database, Email & OpenRouter)

## 1. Environment Variables

Copy `.env.example` to `.env` in the repository root (and `frontend/.env` if deploying frontend separately):

- `DATABASE_URL`: Supabase PostgreSQL connection string (`postgresql+psycopg://...`) or `sqlite:///./maildesk_dev.db` for local dev.
- `JWT_SECRET_KEY`: High-entropy random secret (`python -c "import secrets; print(secrets.token_urlsafe(48))"`).
- `CREDENTIAL_ENCRYPTION_KEY`: 32-byte URL-safe base64 Fernet key (`python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`). **Required in production.**
- `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`: Required for Supabase Auth and private `email-attachments` bucket storage.
- `OPENROUTER_API_KEY`: Optional server-wide fallback key (company admins can also configure an encrypted per-company key in **Settings -> AI & Catalog**).
- `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`: Managed Redis connection strings. Set `CELERY_ALWAYS_EAGER=false` in production when running separate Celery worker & beat processes.

## 2. Database Migrations (Supabase PostgreSQL)

Run the SQL scripts in order inside the Supabase SQL Editor or `psql`:

1. `database/migrations/001_initial_schema.sql` — creates all tables, triggers, constraints, and indexes.
2. `database/migrations/002_rls_policies.sql` — enables Row Level Security, role helper functions, and creates the private `email-attachments` Storage bucket.
3. `database/seed/001_default_seed.sql` — optional baseline seed for `PTC Trade System`.

## 3. Email Integration Setup

Navigate to **Settings -> Email Integration**:

- **Gmail**:
  - Enable 2-Step Verification on the Google account and generate an **App Password** (or configure OAuth 2.0 XOAUTH2).
  - IMAP: `imap.gmail.com`, port `993`, `SSL/TLS`.
  - SMTP: `smtp.gmail.com`, port `465` (`SSL/TLS`) or `587` (`STARTTLS`).
- **Microsoft 365 / Outlook**:
  - IMAP: `outlook.office365.com`, port `993`, `SSL/TLS`.
  - SMTP: `smtp.office365.com`, port `587`, `STARTTLS`.
  - Select **OAuth 2.0 (XOAUTH2)** and supply a valid Microsoft Graph/IMAP+SMTP OAuth access token when modern authentication is enforced by your tenant.
- **Custom Company Domain**:
  - Enter your mail server's IMAP/SMTP hostnames, ports, security mode, and credentials.
- Click **Test Connection** before clicking **Save & Connect Mailbox**.

## 4. OpenRouter AI Setup

1. Create an API key at [https://openrouter.ai/keys](https://openrouter.ai/keys).
2. Either set `OPENROUTER_API_KEY` in backend `.env` or enter it in **Settings -> AI & Catalog** (stored encrypted in PostgreSQL).
3. Recommended models: `openai/gpt-4o-mini`, `anthropic/claude-3.5-haiku`, or `google/gemini-2.0-flash-001`.

## 5. Local Development Commands

```bash
# Terminal 1: Backend API
cd backend
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# Terminal 2 (optional when Redis is running): Celery Worker + Beat
celery -A app.workers.celery_app worker --loglevel=info
celery -A app.workers.celery_app beat --loglevel=info

# Terminal 3: Frontend
cd frontend
npm run dev
```

To create a clearly marked sample dataset for local testing:
```bash
cd backend
.venv\Scripts\python.exe -m app.seed_demo
```
Sample logins created by `seed_demo`:
- Owner: `owner@ptctrade.example.com` / `OwnerPass123!`
- Manager: `manager@ptctrade.example.com` / `ManagerPass123!`
- Employee: `employee@ptctrade.example.com` / `EmployeePass123!`
