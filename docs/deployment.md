# Production Deployment Checklist

## 1. Database & Storage (Supabase)
1. Open your Supabase project (`vacherfwfrjhgmlyomec`) → **SQL Editor**.
2. Run the SQL migrations in exact order:
   - `database/migrations/001_initial_schema.sql`
   - `database/migrations/002_rls_policies.sql`
   - `database/migrations/003_catalog_availability.sql`
3. From **Project Settings → Database**, copy the **Connection String (URI)** (`postgresql://...`) for `DATABASE_URL` (use the Session/Transaction Pooler URI on port `6543` or direct URI with `?sslmode=require`; SQLAlchemy automatically adapts `postgres://` / `postgresql://` to `postgresql+psycopg://`).
4. From **Project Settings → API / JWT Settings**, copy `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, and `SUPABASE_JWT_SECRET`.
5. **Security Reminder**: Rotate `SUPABASE_SERVICE_ROLE_KEY`, `OPENROUTER_API_KEY`, and any test Gmail App Passwords before opening production traffic if they were ever shared in logs or chat.

## 2. Redis (Upstash / Managed Redis)
Provision a managed Redis instance and copy the `rediss://` or `redis://` URI for `REDIS_URL`, `CELERY_BROKER_URL`, and `CELERY_RESULT_BACKEND`.

## 3. Backend API + Background Workers (Render or Railway)
`render.yaml` defines three services from `backend/` (and `backend/Dockerfile` is included for container deployments on Railway/Render/Fly):
1. **Web API**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT` (Health check: `/api/health/live`)
2. **IMAP Monitor Worker**: `python -m app.workers.imap_monitor` (handles fast multi-tenant IMAP IDLE & polling sync + AI classification + auto-acknowledgements)
3. **Celery Worker + Beat** (when Redis is configured): `celery -A app.workers.celery_app worker -B --loglevel=info`

Required Backend Environment Variables:
- `APP_NAME="ptc"`
- `APP_ENV=production`
- `DEBUG=false`
- `DATABASE_URL=<Supabase Postgres URI>`
- `JWT_SECRET_KEY=<64+ char random secret>`
- `CREDENTIAL_ENCRYPTION_KEY=<32-byte Fernet key>`
- `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`
- `OPENROUTER_API_KEY=<platform fallback key, optional if tenants enter their own>`
- `CORS_ORIGINS=https://your-vercel-app.vercel.app`
- `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`, `CELERY_ALWAYS_EAGER=false` (if using Celery)
- `BREVO_API_KEY` or `RESEND_API_KEY` (optional HTTPS port 443 email relay fallback if deploying on Render Free where outbound SMTP ports 465/587 are blocked; `HTTP_EMAIL_FROM` optional override)

## 4. Frontend (Vercel)
1. Push the repository to GitHub (`.gitignore` excludes `.env`, `frontend/.env`, `.venv/`, `*.db`).
2. Import the repository in **Vercel** with **Root Directory** set to `frontend`.
3. `frontend/vercel.json` is preconfigured for Vite SPA routing.
4. Set Vercel Environment Variables:
   - `VITE_API_BASE_URL=https://your-backend-service.onrender.com/api`
   - `VITE_SUPABASE_URL=https://vacherfwfrjhgmlyomec.supabase.co`
   - `VITE_SUPABASE_ANON_KEY=<Supabase publishable/anon key>`
   - **NEVER** put `SUPABASE_SERVICE_ROLE_KEY`, `OPENROUTER_API_KEY`, or `CREDENTIAL_ENCRYPTION_KEY` in `VITE_*` variables.
5. Deploy and verify `https://your-backend-service.onrender.com/api/health/live` and your Vercel URL!
