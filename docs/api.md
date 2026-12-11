# REST API Reference

Interactive Swagger documentation is served by FastAPI at `/api/docs` (OpenAPI schema at `/api/openapi.json`).

## Authentication
- `POST /api/auth/login` — Authenticate and receive Bearer JWT + user profile.
- `POST /api/auth/register-company` — Provision a new company tenant, Owner account, and default categories/templates.
- `POST /api/auth/logout` — Log sign-out activity.
- `GET /api/auth/me` — Return authenticated user profile and role.

## Email Accounts
- `GET /api/email-accounts/providers` — Provider presets (Gmail, Microsoft 365, Custom).
- `GET /api/email-accounts` — List company mailboxes (secrets omitted).
- `POST /api/email-accounts/test` — Live IMAP/SMTP connection verification.
- `POST /api/email-accounts/connect` — Encrypt credentials and save mailbox.
- `POST /api/email-accounts/{id}/sync` — Trigger incremental IMAP UID sync.
- `POST /api/email-accounts/{id}/disconnect` & `DELETE /api/email-accounts/{id}`

## Emails & Attachments
- `GET /api/emails` — Filter by `folder`, `product_category`, `email_purpose`, `priority`, `search`, `sort_by`, `page`, `page_size`.
- `GET /api/emails/{id}` — Full email, sanitized HTML, AI classification, customer profile, attachments, replies, thread history, internal notes.
- `PATCH /api/emails/{id}` — Manual category/purpose/priority/status overrides.
- `POST /api/emails/{id}/read`, `/archive`, `/assign`, `/resolve`, `/notes`, `/bulk`, `/retry-acknowledgement`.
- `GET /api/emails/{id}/attachments/{attachment_id}/download` — Tenant-authorized binary download.

## AI & Replies
- `POST /api/ai/classify/{email_id}` — Classify or retry AI classification.
- `POST /api/ai/generate-reply/{email_id}` — Generate verified catalog-aware reply draft.
- `POST /api/ai/regenerate-reply/{email_id}` — Refine draft (`regenerate`, `shorter`, `more_professional`).
- `POST /api/replies/draft`, `POST /api/replies/send` (requires `explicit_approval: true`), `GET /api/replies/{email_id}`.

## Quotations, Customers, Categories, Automation & Analytics
- `GET /api/quotations`, `GET /api/quotations/{id}`, `PATCH /api/quotations/{id}`, `POST /api/quotations/{id}/generate-draft`, `POST /api/quotations/{id}/send`.
- `GET /api/customers`, `POST /api/customers`, `GET /api/customers/{id}`, `PATCH /api/customers/{id}`, `POST /api/customers/{id}/merge`.
- `GET /api/categories`, `POST /api/categories`, `PATCH /api/categories/{id}`, `DELETE /api/categories/{id}`.
- `GET /api/automation/rules`, `POST /api/automation/rules`, `PATCH /api/automation/rules/{id}`, `DELETE /api/automation/rules/{id}`.
- `GET /api/templates`, `POST /api/templates`, `PATCH /api/templates/{id}`, `POST /api/templates/{id}/preview`.
- `GET /api/analytics/overview`, `/email-volume`, `/product-demand`, `/email-purpose`, `/response-performance`.
- `GET /api/health/live`, `GET /api/health/system`.
