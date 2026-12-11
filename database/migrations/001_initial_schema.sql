-- Industrial AI MailDesk - Initial PostgreSQL / Supabase Schema Migration
-- Migration: 001_initial_schema.sql
-- Normalized multi-tenant schema with UUID primary keys, strict constraints,
-- structured JSONB storage, and performance indexes.

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ============================================================================
-- HELPER FUNCTIONS
-- ============================================================================

CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ============================================================================
-- 1. COMPANIES
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.companies (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    slug TEXT UNIQUE NOT NULL,
    logo_url TEXT,
    address TEXT,
    website TEXT,
    contact_email TEXT,
    contact_phone TEXT,
    default_signature TEXT,
    -- AI Configuration (encrypted at rest at application layer)
    openrouter_api_key_encrypted TEXT,
    ai_model TEXT NOT NULL DEFAULT 'openai/gpt-4o-mini',
    ai_temperature NUMERIC(3, 2) NOT NULL DEFAULT 0.10,
    ai_max_tokens INTEGER NOT NULL DEFAULT 1200,
    ai_confidence_threshold NUMERIC(3, 2) NOT NULL DEFAULT 0.70,
    ai_classification_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    ai_reply_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    -- Automation global flags
    auto_acknowledgement_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    spam_protection_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    duplicate_protection_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    human_approval_required BOOLEAN NOT NULL DEFAULT TRUE,
    ack_sender_display_name TEXT NOT NULL DEFAULT 'PTC Trade System',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TRIGGER trg_companies_updated_at
    BEFORE UPDATE ON public.companies
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- ============================================================================
-- 2. PROFILES (Linked to Supabase auth.users)
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.profiles (
    id UUID PRIMARY KEY, -- matches auth.users.id in Supabase
    company_id UUID NOT NULL REFERENCES public.companies(id) ON DELETE CASCADE,
    email TEXT NOT NULL,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('owner', 'admin', 'manager', 'employee')),
    avatar_url TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    last_login_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (company_id, email)
);

CREATE INDEX idx_profiles_company_id ON public.profiles(company_id);
CREATE INDEX idx_profiles_email ON public.profiles(email);

CREATE TRIGGER trg_profiles_updated_at
    BEFORE UPDATE ON public.profiles
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- ============================================================================
-- 3. EMPLOYEES
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.employees (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES public.companies(id) ON DELETE CASCADE,
    profile_id UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    employee_code TEXT,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('owner', 'admin', 'manager', 'employee')),
    department TEXT,
    phone TEXT,
    job_title TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    max_active_enquiries INTEGER NOT NULL DEFAULT 50,
    permitted_mailbox_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    password_hash TEXT, -- Used only for standalone/local fallback auth when Supabase Auth is not active
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (company_id, email)
);

CREATE INDEX idx_employees_company_id ON public.employees(company_id);
CREATE INDEX idx_employees_profile_id ON public.employees(profile_id);
CREATE INDEX idx_employees_role ON public.employees(company_id, role);

CREATE TRIGGER trg_employees_updated_at
    BEFORE UPDATE ON public.employees
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- ============================================================================
-- 4. EMAIL ACCOUNTS
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.email_accounts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES public.companies(id) ON DELETE CASCADE,
    account_name TEXT NOT NULL,
    provider TEXT NOT NULL CHECK (provider IN ('gmail', 'microsoft_365', 'custom_imap')),
    email_address TEXT NOT NULL,
    sender_name TEXT NOT NULL,
    sender_email TEXT NOT NULL,
    -- IMAP settings
    imap_host TEXT NOT NULL,
    imap_port INTEGER NOT NULL DEFAULT 993,
    imap_security TEXT NOT NULL DEFAULT 'ssl_tls' CHECK (imap_security IN ('ssl_tls', 'starttls', 'none')),
    imap_username TEXT NOT NULL,
    imap_password_encrypted TEXT,
    imap_folder TEXT NOT NULL DEFAULT 'INBOX',
    imap_idle_supported BOOLEAN NOT NULL DEFAULT TRUE,
    -- SMTP settings
    smtp_host TEXT NOT NULL,
    smtp_port INTEGER NOT NULL DEFAULT 465,
    smtp_security TEXT NOT NULL DEFAULT 'ssl_tls' CHECK (smtp_security IN ('ssl_tls', 'starttls', 'none')),
    smtp_auth_method TEXT NOT NULL DEFAULT 'password' CHECK (smtp_auth_method IN ('password', 'oauth2')),
    smtp_username TEXT NOT NULL,
    smtp_password_encrypted TEXT,
    oauth_tokens_encrypted TEXT,
    -- Sync & Health
    polling_interval_seconds INTEGER NOT NULL DEFAULT 60,
    last_uid_synced BIGINT NOT NULL DEFAULT 0,
    last_synced_at TIMESTAMPTZ,
    connection_status TEXT NOT NULL DEFAULT 'pending' CHECK (connection_status IN ('connected', 'pending', 'error', 'disconnected')),
    last_error TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (company_id, email_address)
);

CREATE INDEX idx_email_accounts_company_id ON public.email_accounts(company_id);
CREATE INDEX idx_email_accounts_status ON public.email_accounts(connection_status, is_active);

CREATE TRIGGER trg_email_accounts_updated_at
    BEFORE UPDATE ON public.email_accounts
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- ============================================================================
-- 7. EMAIL CATEGORIES (Created before emails/classifications for FK references)
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.email_categories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES public.companies(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    slug TEXT NOT NULL,
    category_type TEXT NOT NULL CHECK (category_type IN ('product', 'purpose')),
    description TEXT,
    color TEXT NOT NULL DEFAULT '#1E3A5F',
    is_system_default BOOLEAN NOT NULL DEFAULT FALSE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    auto_ack_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (company_id, category_type, slug)
);

CREATE INDEX idx_email_categories_company_type ON public.email_categories(company_id, category_type, is_active);

CREATE TRIGGER trg_email_categories_updated_at
    BEFORE UPDATE ON public.email_categories
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- ============================================================================
-- 9. CUSTOMERS
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.customers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES public.companies(id) ON DELETE CASCADE,
    email TEXT NOT NULL,
    full_name TEXT,
    company_name TEXT,
    phone TEXT,
    country TEXT,
    total_emails INTEGER NOT NULL DEFAULT 0,
    first_contact_at TIMESTAMPTZ,
    last_contact_at TIMESTAMPTZ,
    assigned_employee_id UUID REFERENCES public.employees(id) ON DELETE SET NULL,
    notes TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    merged_into_customer_id UUID REFERENCES public.customers(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (company_id, email)
);

CREATE INDEX idx_customers_company_id ON public.customers(company_id);
CREATE INDEX idx_customers_email ON public.customers(company_id, email);
CREATE INDEX idx_customers_assigned ON public.customers(assigned_employee_id);

CREATE TRIGGER trg_customers_updated_at
    BEFORE UPDATE ON public.customers
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- ============================================================================
-- 6. EMAIL THREADS
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.email_threads (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES public.companies(id) ON DELETE CASCADE,
    email_account_id UUID REFERENCES public.email_accounts(id) ON DELETE SET NULL,
    customer_id UUID REFERENCES public.customers(id) ON DELETE SET NULL,
    subject_normalized TEXT NOT NULL,
    root_message_id TEXT,
    last_message_id TEXT,
    message_count INTEGER NOT NULL DEFAULT 1,
    last_activity_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'pending_reply', 'resolved', 'archived')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_email_threads_company ON public.email_threads(company_id, last_activity_at DESC);
CREATE INDEX idx_email_threads_root_msg ON public.email_threads(company_id, root_message_id);
CREATE INDEX idx_email_threads_customer ON public.email_threads(customer_id);

CREATE TRIGGER trg_email_threads_updated_at
    BEFORE UPDATE ON public.email_threads
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- ============================================================================
-- 5. EMAILS
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.emails (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES public.companies(id) ON DELETE CASCADE,
    email_account_id UUID NOT NULL REFERENCES public.email_accounts(id) ON DELETE CASCADE,
    thread_id UUID REFERENCES public.email_threads(id) ON DELETE SET NULL,
    customer_id UUID REFERENCES public.customers(id) ON DELETE SET NULL,
    assigned_employee_id UUID REFERENCES public.employees(id) ON DELETE SET NULL,
    -- RFC Headers & Identity
    message_id TEXT NOT NULL,
    imap_uid BIGINT,
    in_reply_to TEXT,
    references_header JSONB NOT NULL DEFAULT '[]'::jsonb,
    direction TEXT NOT NULL DEFAULT 'inbound' CHECK (direction IN ('inbound', 'outbound')),
    sender_name TEXT,
    sender_email TEXT NOT NULL,
    recipient_emails JSONB NOT NULL DEFAULT '[]'::jsonb,
    cc_emails JSONB NOT NULL DEFAULT '[]'::jsonb,
    subject TEXT NOT NULL DEFAULT '(No Subject)',
    body_text TEXT NOT NULL DEFAULT '',
    body_html_sanitized TEXT,
    snippet TEXT,
    raw_headers JSONB NOT NULL DEFAULT '{}'::jsonb,
    received_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    -- Classification & Workflow State
    product_category TEXT,
    email_purpose TEXT,
    purpose_labels JSONB NOT NULL DEFAULT '[]'::jsonb,
    priority TEXT NOT NULL DEFAULT 'Normal' CHECK (priority IN ('Urgent', 'High', 'Normal', 'Low')),
    status TEXT NOT NULL DEFAULT 'new' CHECK (status IN ('new', 'pending_reply', 'replied', 'resolved', 'archived', 'spam')),
    ai_status TEXT NOT NULL DEFAULT 'pending' CHECK (ai_status IN ('pending', 'processing', 'completed', 'failed', 'skipped')),
    ack_status TEXT NOT NULL DEFAULT 'pending' CHECK (ack_status IN ('pending', 'sent', 'failed', 'skipped', 'not_required')),
    ack_sent_at TIMESTAMPTZ,
    ack_error TEXT,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    is_important BOOLEAN NOT NULL DEFAULT FALSE,
    is_archived BOOLEAN NOT NULL DEFAULT FALSE,
    is_spam BOOLEAN NOT NULL DEFAULT FALSE,
    is_auto_generated BOOLEAN NOT NULL DEFAULT FALSE,
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    requires_human_review BOOLEAN NOT NULL DEFAULT FALSE,
    first_replied_at TIMESTAMPTZ,
    resolved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    -- Enforce unique Message-ID per connected mailbox for idempotency
    UNIQUE (email_account_id, message_id)
);

CREATE INDEX idx_emails_company_received ON public.emails(company_id, received_at DESC);
CREATE INDEX idx_emails_sender ON public.emails(company_id, sender_email);
CREATE INDEX idx_emails_subject ON public.emails(company_id, subject);
CREATE INDEX idx_emails_message_id ON public.emails(message_id);
CREATE INDEX idx_emails_status ON public.emails(company_id, status, is_read, is_archived);
CREATE INDEX idx_emails_category ON public.emails(company_id, product_category, email_purpose);
CREATE INDEX idx_emails_priority ON public.emails(company_id, priority);
CREATE INDEX idx_emails_assigned ON public.emails(assigned_employee_id, status);
CREATE INDEX idx_emails_thread ON public.emails(thread_id, received_at ASC);

CREATE TRIGGER trg_emails_updated_at
    BEFORE UPDATE ON public.emails
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- ============================================================================
-- 8. EMAIL CLASSIFICATIONS
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.email_classifications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES public.companies(id) ON DELETE CASCADE,
    email_id UUID NOT NULL REFERENCES public.emails(id) ON DELETE CASCADE,
    model_used TEXT NOT NULL,
    product_category TEXT NOT NULL,
    email_category TEXT NOT NULL,
    purpose_labels JSONB NOT NULL DEFAULT '[]'::jsonb,
    intent TEXT,
    priority TEXT NOT NULL CHECK (priority IN ('Urgent', 'High', 'Normal', 'Low')),
    customer_name TEXT,
    company_name TEXT,
    product_name TEXT,
    quantity TEXT,
    specifications JSONB NOT NULL DEFAULT '[]'::jsonb,
    delivery_location TEXT,
    requested_delivery_date TEXT,
    budget TEXT,
    customer_requirements TEXT,
    recommended_action TEXT,
    confidence NUMERIC(4, 3) NOT NULL DEFAULT 0.000,
    requires_human_review BOOLEAN NOT NULL DEFAULT TRUE,
    acknowledgement_required BOOLEAN NOT NULL DEFAULT TRUE,
    raw_output JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_manual_override BOOLEAN NOT NULL DEFAULT FALSE,
    overridden_by_employee_id UUID REFERENCES public.employees(id) ON DELETE SET NULL,
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (email_id)
);

CREATE INDEX idx_email_classifications_company ON public.email_classifications(company_id);
CREATE INDEX idx_email_classifications_category ON public.email_classifications(company_id, product_category, email_category);

CREATE TRIGGER trg_email_classifications_updated_at
    BEFORE UPDATE ON public.email_classifications
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- ============================================================================
-- 10. EMAIL ATTACHMENTS
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.email_attachments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES public.companies(id) ON DELETE CASCADE,
    email_id UUID NOT NULL REFERENCES public.emails(id) ON DELETE CASCADE,
    filename TEXT NOT NULL,
    content_type TEXT NOT NULL,
    file_size_bytes BIGINT NOT NULL DEFAULT 0,
    storage_bucket TEXT NOT NULL DEFAULT 'email-attachments',
    storage_path TEXT NOT NULL,
    checksum_sha256 TEXT,
    scan_status TEXT NOT NULL DEFAULT 'clean' CHECK (scan_status IN ('pending', 'clean', 'quarantined', 'skipped')),
    extracted_text TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_email_attachments_email ON public.email_attachments(email_id);
CREATE INDEX idx_email_attachments_company ON public.email_attachments(company_id);

CREATE TRIGGER trg_email_attachments_updated_at
    BEFORE UPDATE ON public.email_attachments
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- ============================================================================
-- 11. EMAIL TEMPLATES
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.email_templates (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES public.companies(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    slug TEXT NOT NULL,
    template_type TEXT NOT NULL CHECK (template_type IN ('acknowledgement', 'reply', 'signature')),
    category_match TEXT, -- e.g., 'Copper Products', 'Quotation Request', or NULL for default
    purpose_match TEXT,
    subject_template TEXT NOT NULL,
    body_template TEXT NOT NULL,
    is_default BOOLEAN NOT NULL DEFAULT FALSE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (company_id, slug)
);

CREATE INDEX idx_email_templates_company ON public.email_templates(company_id, template_type, is_active);

CREATE TRIGGER trg_email_templates_updated_at
    BEFORE UPDATE ON public.email_templates
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- ============================================================================
-- 12. AUTOMATION RULES
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.automation_rules (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES public.companies(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    description TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    priority_order INTEGER NOT NULL DEFAULT 100,
    -- Match criteria
    match_product_category TEXT,
    match_email_purpose TEXT,
    match_priority TEXT,
    -- Actions
    send_acknowledgement BOOLEAN NOT NULL DEFAULT TRUE,
    template_id UUID REFERENCES public.email_templates(id) ON DELETE SET NULL,
    auto_assign_employee_id UUID REFERENCES public.employees(id) ON DELETE SET NULL,
    require_human_review BOOLEAN NOT NULL DEFAULT FALSE,
    escalate_if_urgent BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_automation_rules_company ON public.automation_rules(company_id, is_active, priority_order);

CREATE TRIGGER trg_automation_rules_updated_at
    BEFORE UPDATE ON public.automation_rules
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- ============================================================================
-- 13. EMAIL REPLIES (Covers acknowledgements, AI drafts, manual drafts, sent replies)
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.email_replies (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES public.companies(id) ON DELETE CASCADE,
    email_id UUID NOT NULL REFERENCES public.emails(id) ON DELETE CASCADE,
    email_account_id UUID REFERENCES public.email_accounts(id) ON DELETE SET NULL,
    employee_id UUID REFERENCES public.employees(id) ON DELETE SET NULL,
    template_id UUID REFERENCES public.email_templates(id) ON DELETE SET NULL,
    reply_type TEXT NOT NULL CHECK (reply_type IN ('acknowledgement', 'employee_reply', 'quotation_reply', 'ai_draft')),
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'queued', 'sent', 'failed')),
    recipient_email TEXT NOT NULL,
    cc_emails JSONB NOT NULL DEFAULT '[]'::jsonb,
    subject TEXT NOT NULL,
    body_text TEXT NOT NULL,
    body_html TEXT,
    message_id TEXT,
    in_reply_to TEXT,
    references_header JSONB NOT NULL DEFAULT '[]'::jsonb,
    ai_generated BOOLEAN NOT NULL DEFAULT FALSE,
    smtp_response TEXT,
    failure_reason TEXT,
    sent_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_email_replies_email ON public.email_replies(email_id, created_at DESC);
CREATE INDEX idx_email_replies_company_status ON public.email_replies(company_id, reply_type, status);

CREATE TRIGGER trg_email_replies_updated_at
    BEFORE UPDATE ON public.email_replies
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- ============================================================================
-- 14. EMAIL ASSIGNMENTS
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.email_assignments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES public.companies(id) ON DELETE CASCADE,
    email_id UUID NOT NULL REFERENCES public.emails(id) ON DELETE CASCADE,
    assigned_to_employee_id UUID NOT NULL REFERENCES public.employees(id) ON DELETE CASCADE,
    assigned_by_employee_id UUID REFERENCES public.employees(id) ON DELETE SET NULL,
    assignment_status TEXT NOT NULL DEFAULT 'assigned' CHECK (assignment_status IN ('assigned', 'in_progress', 'escalated', 'resolved', 'reassigned')),
    resolution_status TEXT NOT NULL DEFAULT 'open' CHECK (resolution_status IN ('open', 'pending_customer', 'resolved')),
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at TIMESTAMPTZ,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_email_assignments_company ON public.email_assignments(company_id, assigned_to_employee_id);
CREATE INDEX idx_email_assignments_email ON public.email_assignments(email_id);

CREATE TRIGGER trg_email_assignments_updated_at
    BEFORE UPDATE ON public.email_assignments
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- ============================================================================
-- 15. INTERNAL NOTES
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.internal_notes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES public.companies(id) ON DELETE CASCADE,
    email_id UUID REFERENCES public.emails(id) ON DELETE CASCADE,
    customer_id UUID REFERENCES public.customers(id) ON DELETE CASCADE,
    author_employee_id UUID NOT NULL REFERENCES public.employees(id) ON DELETE CASCADE,
    note_text TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_internal_notes_email ON public.internal_notes(email_id, created_at DESC);
CREATE INDEX idx_internal_notes_customer ON public.internal_notes(customer_id, created_at DESC);

CREATE TRIGGER trg_internal_notes_updated_at
    BEFORE UPDATE ON public.internal_notes
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- ============================================================================
-- 16. ACTIVITY LOGS
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.activity_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES public.companies(id) ON DELETE CASCADE,
    actor_employee_id UUID REFERENCES public.employees(id) ON DELETE SET NULL,
    email_id UUID REFERENCES public.emails(id) ON DELETE SET NULL,
    customer_id UUID REFERENCES public.customers(id) ON DELETE SET NULL,
    event_type TEXT NOT NULL,
    level TEXT NOT NULL DEFAULT 'info' CHECK (level IN ('info', 'warning', 'error')),
    message TEXT NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_activity_logs_company_created ON public.activity_logs(company_id, created_at DESC);
CREATE INDEX idx_activity_logs_event_type ON public.activity_logs(company_id, event_type);

CREATE TRIGGER trg_activity_logs_updated_at
    BEFORE UPDATE ON public.activity_logs
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- ============================================================================
-- 17. EMAIL PROCESSING JOBS (Idempotency, locking, retries, backoff)
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.email_processing_jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES public.companies(id) ON DELETE CASCADE,
    email_account_id UUID REFERENCES public.email_accounts(id) ON DELETE CASCADE,
    email_id UUID REFERENCES public.emails(id) ON DELETE CASCADE,
    job_type TEXT NOT NULL CHECK (job_type IN ('imap_sync', 'ai_classify', 'send_ack', 'send_reply')),
    idempotency_key TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'running', 'completed', 'failed', 'retrying')),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 5,
    locked_at TIMESTAMPTZ,
    locked_by TEXT,
    next_retry_at TIMESTAMPTZ,
    last_error TEXT,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (idempotency_key)
);

CREATE INDEX idx_processing_jobs_status ON public.email_processing_jobs(company_id, job_type, status, next_retry_at);

CREATE TRIGGER trg_email_processing_jobs_updated_at
    BEFORE UPDATE ON public.email_processing_jobs
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- ============================================================================
-- 18. AI USAGE LOGS
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.ai_usage_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES public.companies(id) ON DELETE CASCADE,
    email_id UUID REFERENCES public.emails(id) ON DELETE SET NULL,
    employee_id UUID REFERENCES public.employees(id) ON DELETE SET NULL,
    operation TEXT NOT NULL CHECK (operation IN ('classify', 'repair_json', 'generate_reply', 'regenerate_reply')),
    model TEXT NOT NULL,
    prompt_tokens INTEGER NOT NULL DEFAULT 0,
    completion_tokens INTEGER NOT NULL DEFAULT 0,
    total_tokens INTEGER NOT NULL DEFAULT 0,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    success BOOLEAN NOT NULL DEFAULT TRUE,
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_ai_usage_logs_company ON public.ai_usage_logs(company_id, created_at DESC);

CREATE TRIGGER trg_ai_usage_logs_updated_at
    BEFORE UPDATE ON public.ai_usage_logs
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- ============================================================================
-- 19. QUOTATION REQUESTS (Supports Section 15 Quotation Workflow)
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.quotation_requests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES public.companies(id) ON DELETE CASCADE,
    email_id UUID NOT NULL REFERENCES public.emails(id) ON DELETE CASCADE,
    customer_id UUID REFERENCES public.customers(id) ON DELETE SET NULL,
    assigned_employee_id UUID REFERENCES public.employees(id) ON DELETE SET NULL,
    reference_number TEXT NOT NULL,
    product_name TEXT,
    product_category TEXT,
    quantity TEXT,
    specifications JSONB NOT NULL DEFAULT '[]'::jsonb,
    delivery_location TEXT,
    requested_delivery_date TEXT,
    additional_requirements TEXT,
    -- Commercial details entered manually by employee (never fabricated by AI)
    unit_price NUMERIC(14, 2),
    currency TEXT NOT NULL DEFAULT 'USD',
    total_price NUMERIC(14, 2),
    commercial_terms TEXT,
    lead_time TEXT,
    validity_days INTEGER NOT NULL DEFAULT 15,
    quotation_draft TEXT,
    status TEXT NOT NULL DEFAULT 'pending_review' CHECK (status IN ('pending_review', 'in_preparation', 'draft_ready', 'approved', 'sent', 'declined')),
    approved_by_employee_id UUID REFERENCES public.employees(id) ON DELETE SET NULL,
    approved_at TIMESTAMPTZ,
    sent_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (email_id),
    UNIQUE (company_id, reference_number)
);

CREATE INDEX idx_quotation_requests_company ON public.quotation_requests(company_id, status, created_at DESC);

CREATE TRIGGER trg_quotation_requests_updated_at
    BEFORE UPDATE ON public.quotation_requests
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- ============================================================================
-- 20. PRODUCT CATALOG (Verified products/pricing for AI Reply Assistant)
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.product_catalog (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES public.companies(id) ON DELETE CASCADE,
    sku TEXT NOT NULL,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    specifications TEXT,
    unit TEXT NOT NULL DEFAULT 'unit',
    verified_unit_price NUMERIC(14, 2),
    currency TEXT NOT NULL DEFAULT 'USD',
    moq INTEGER,
    in_stock BOOLEAN NOT NULL DEFAULT TRUE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (company_id, sku)
);

CREATE INDEX idx_product_catalog_company ON public.product_catalog(company_id, category, is_active);

CREATE TRIGGER trg_product_catalog_updated_at
    BEFORE UPDATE ON public.product_catalog
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();
