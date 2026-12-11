-- Industrial AI MailDesk - Supabase Row Level Security & Storage Policies
-- Migration: 002_rls_policies.sql
-- Enforces strict tenant isolation (company_id) and role-based access control at DB level.

-- ============================================================================
-- AUTH CONTEXT HELPER FUNCTIONS
-- ============================================================================

CREATE OR REPLACE FUNCTION public.current_user_company_id()
RETURNS UUID
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT company_id
    FROM public.profiles
    WHERE id = auth.uid() AND is_active = TRUE
    LIMIT 1;
$$;

CREATE OR REPLACE FUNCTION public.current_user_role()
RETURNS TEXT
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT role
    FROM public.profiles
    WHERE id = auth.uid() AND is_active = TRUE
    LIMIT 1;
$$;

CREATE OR REPLACE FUNCTION public.current_employee_id()
RETURNS UUID
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT id
    FROM public.employees
    WHERE profile_id = auth.uid() AND is_active = TRUE
    LIMIT 1;
$$;

CREATE OR REPLACE FUNCTION public.is_company_admin()
RETURNS BOOLEAN
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT COALESCE(public.current_user_role() IN ('owner', 'admin'), FALSE);
$$;

CREATE OR REPLACE FUNCTION public.is_company_manager_or_admin()
RETURNS BOOLEAN
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT COALESCE(public.current_user_role() IN ('owner', 'admin', 'manager'), FALSE);
$$;

-- ============================================================================
-- ENABLE ROW LEVEL SECURITY ON ALL TENANT TABLES
-- ============================================================================

ALTER TABLE public.companies ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.employees ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.email_accounts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.emails ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.email_threads ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.email_categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.email_classifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.customers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.email_attachments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.email_templates ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.automation_rules ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.email_replies ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.email_assignments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.internal_notes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.activity_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.email_processing_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ai_usage_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.quotation_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.product_catalog ENABLE ROW LEVEL SECURITY;

-- ============================================================================
-- COMPANIES POLICIES
-- ============================================================================
CREATE POLICY companies_select_own ON public.companies
    FOR SELECT USING (id = public.current_user_company_id());

CREATE POLICY companies_update_admin ON public.companies
    FOR UPDATE USING (id = public.current_user_company_id() AND public.is_company_admin())
    WITH CHECK (id = public.current_user_company_id() AND public.is_company_admin());

-- ============================================================================
-- PROFILES & EMPLOYEES POLICIES
-- ============================================================================
CREATE POLICY profiles_select_company ON public.profiles
    FOR SELECT USING (company_id = public.current_user_company_id());

CREATE POLICY profiles_manage_admin ON public.profiles
    FOR ALL USING (company_id = public.current_user_company_id() AND public.is_company_admin())
    WITH CHECK (company_id = public.current_user_company_id() AND public.is_company_admin());

CREATE POLICY employees_select_company ON public.employees
    FOR SELECT USING (company_id = public.current_user_company_id());

CREATE POLICY employees_manage_admin ON public.employees
    FOR ALL USING (company_id = public.current_user_company_id() AND public.is_company_admin())
    WITH CHECK (company_id = public.current_user_company_id() AND public.is_company_admin());

-- ============================================================================
-- EMAIL ACCOUNTS (Owner/Admin only for management, never expose secrets via view)
-- ============================================================================
CREATE POLICY email_accounts_select_company ON public.email_accounts
    FOR SELECT USING (
        company_id = public.current_user_company_id()
        AND public.is_company_manager_or_admin()
    );

CREATE POLICY email_accounts_manage_admin ON public.email_accounts
    FOR ALL USING (company_id = public.current_user_company_id() AND public.is_company_admin())
    WITH CHECK (company_id = public.current_user_company_id() AND public.is_company_admin());

-- ============================================================================
-- EMAILS (Admins/Managers see all company emails; Employees see assigned or permitted mailboxes)
-- ============================================================================
CREATE POLICY emails_select_rbac ON public.emails
    FOR SELECT USING (
        company_id = public.current_user_company_id()
        AND (
            public.is_company_manager_or_admin()
            OR assigned_employee_id = public.current_employee_id()
            OR EXISTS (
                SELECT 1 FROM public.employees e
                WHERE e.id = public.current_employee_id()
                  AND e.company_id = public.emails.company_id
                  AND e.permitted_mailbox_ids @> to_jsonb(ARRAY[public.emails.email_account_id::text])
            )
        )
    );

CREATE POLICY emails_update_rbac ON public.emails
    FOR UPDATE USING (
        company_id = public.current_user_company_id()
        AND (
            public.is_company_manager_or_admin()
            OR assigned_employee_id = public.current_employee_id()
            OR EXISTS (
                SELECT 1 FROM public.employees e
                WHERE e.id = public.current_employee_id()
                  AND e.company_id = public.emails.company_id
                  AND e.permitted_mailbox_ids @> to_jsonb(ARRAY[public.emails.email_account_id::text])
            )
        )
    )
    WITH CHECK (company_id = public.current_user_company_id());

-- ============================================================================
-- STANDARD COMPANY-ISOLATED POLICIES
-- ============================================================================
CREATE POLICY email_threads_company ON public.email_threads
    FOR ALL USING (company_id = public.current_user_company_id())
    WITH CHECK (company_id = public.current_user_company_id());

CREATE POLICY email_categories_select_company ON public.email_categories
    FOR SELECT USING (company_id = public.current_user_company_id());

CREATE POLICY email_categories_manage_admin ON public.email_categories
    FOR ALL USING (company_id = public.current_user_company_id() AND public.is_company_admin())
    WITH CHECK (company_id = public.current_user_company_id() AND public.is_company_admin());

CREATE POLICY email_classifications_company ON public.email_classifications
    FOR ALL USING (company_id = public.current_user_company_id())
    WITH CHECK (company_id = public.current_user_company_id());

CREATE POLICY customers_company ON public.customers
    FOR ALL USING (company_id = public.current_user_company_id())
    WITH CHECK (company_id = public.current_user_company_id());

CREATE POLICY email_attachments_company ON public.email_attachments
    FOR SELECT USING (company_id = public.current_user_company_id());

CREATE POLICY email_templates_select_company ON public.email_templates
    FOR SELECT USING (company_id = public.current_user_company_id());

CREATE POLICY email_templates_manage_admin ON public.email_templates
    FOR ALL USING (company_id = public.current_user_company_id() AND public.is_company_admin())
    WITH CHECK (company_id = public.current_user_company_id() AND public.is_company_admin());

CREATE POLICY automation_rules_select_company ON public.automation_rules
    FOR SELECT USING (company_id = public.current_user_company_id());

CREATE POLICY automation_rules_manage_admin ON public.automation_rules
    FOR ALL USING (company_id = public.current_user_company_id() AND public.is_company_admin())
    WITH CHECK (company_id = public.current_user_company_id() AND public.is_company_admin());

CREATE POLICY email_replies_company ON public.email_replies
    FOR ALL USING (company_id = public.current_user_company_id())
    WITH CHECK (company_id = public.current_user_company_id());

CREATE POLICY email_assignments_company ON public.email_assignments
    FOR ALL USING (company_id = public.current_user_company_id())
    WITH CHECK (company_id = public.current_user_company_id());

CREATE POLICY internal_notes_company ON public.internal_notes
    FOR ALL USING (company_id = public.current_user_company_id())
    WITH CHECK (company_id = public.current_user_company_id());

CREATE POLICY activity_logs_select_company ON public.activity_logs
    FOR SELECT USING (
        company_id = public.current_user_company_id()
        AND public.is_company_manager_or_admin()
    );

CREATE POLICY email_processing_jobs_admin ON public.email_processing_jobs
    FOR SELECT USING (company_id = public.current_user_company_id() AND public.is_company_admin());

CREATE POLICY ai_usage_logs_admin ON public.ai_usage_logs
    FOR SELECT USING (company_id = public.current_user_company_id() AND public.is_company_manager_or_admin());

CREATE POLICY quotation_requests_company ON public.quotation_requests
    FOR ALL USING (company_id = public.current_user_company_id())
    WITH CHECK (company_id = public.current_user_company_id());

CREATE POLICY product_catalog_select_company ON public.product_catalog
    FOR SELECT USING (company_id = public.current_user_company_id());

CREATE POLICY product_catalog_manage_admin ON public.product_catalog
    FOR ALL USING (company_id = public.current_user_company_id() AND public.is_company_admin())
    WITH CHECK (company_id = public.current_user_company_id() AND public.is_company_admin());

-- ============================================================================
-- SUPABASE STORAGE BUCKET FOR ATTACHMENTS (Private bucket, backend signed URLs)
-- ============================================================================
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
    'email-attachments',
    'email-attachments',
    FALSE,
    26214400, -- 25 MB max per attachment
    ARRAY[
        'application/pdf',
        'application/msword',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        'application/vnd.ms-excel',
        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        'text/csv',
        'text/plain',
        'image/png',
        'image/jpeg',
        'image/gif',
        'image/webp'
    ]
)
ON CONFLICT (id) DO NOTHING;
