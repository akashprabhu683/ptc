# System Architecture

## 1. High-Level Topology

```text
+-------------------+       HTTPS / JWT        +------------------------+
| React + Vite SPA  | <----------------------> |   FastAPI REST API     |
| (Vercel)          |                          |   (Render / Railway)   |
+-------------------+                          +-----------+------------+
                                                           |
                     +-------------------------------------+-------------------------------------+
                     |                                     |                                     |
                     v                                     v                                     v
       +---------------------------+         +---------------------------+         +---------------------------+
       | Supabase PostgreSQL + RLS |         | Redis Broker / Results    |         | OpenRouter LLM API        |
       | Supabase Auth & Storage   |         | Celery Worker & Beat      |         | (Backend-Only Secret)     |
       +---------------------------+         +-------------+-------------+         +---------------------------+
                                                           |
                                                           v
                                             +---------------------------+
                                             | IMAP / SMTP Mail Servers  |
                                             | (Gmail, M365, Custom)     |
                                             +---------------------------+
```

## 2. Email Processing Pipeline (Fault-Tolerant)

1. **Ingestion (`EmailAutomationPipeline.process_incoming_email`)**:
   - Checks `(email_account_id, message_id)` uniqueness before creating any record.
   - Upserts `Customer` strictly by `(company_id, email)`—never merges solely by name.
   - Resolves `EmailThread` using `In-Reply-To` and `References` headers.
   - Sanitizes HTML (`nh3`) and extracts plain text (`BeautifulSoup`).
   - Saves the original `Email` and attachment metadata/binaries immediately so downstream AI or SMTP errors cannot cause data loss.
2. **AI Classification (`EmailClassifierService`)**:
   - Wraps customer content in `<UNTRUSTED_CUSTOMER_EMAIL>` tags and strips prompt-injection markers.
   - Validates JSON via Pydantic `AIClassificationOutput`. On malformed JSON, performs one controlled repair call; on API failure, saves `ai_status = "failed"` and flags `requires_human_review = True`.
3. **Quotation Extraction**:
   - Automatically provisions a `QuotationRequest` record when `email_category == "Quotation Request"`.
4. **Acknowledgement Engine (`AcknowledgementService`)**:
   - Enforces eligibility checks (inbound only, non-spam, non-bounce, non-auto-reply, non-self, valid sender, no prior sent ack).
   - Selects category/purpose-matched template or default template.
   - Sends via SMTP with `In-Reply-To`, `References`, and `Auto-Submitted: auto-replied`.
   - Records exact SMTP status (`sent` vs `failed` with `failure_reason`).

## 3. Security & Tenant Isolation

- **Backend**: Every query scopes by `ctx.company_id` via `AuthContext` and applies `apply_email_rbac_filter()` so `employee` users only access assigned emails or permitted mailboxes.
- **Database**: `database/migrations/002_rls_policies.sql` enables Supabase Row Level Security across all 20 tables.
- **Secrets**: IMAP passwords, SMTP passwords, OAuth tokens, and OpenRouter API keys are encrypted using `Fernet` (`CREDENTIAL_ENCRYPTION_KEY`) and are never returned to the frontend.
