export type UserRole = 'owner' | 'admin' | 'manager' | 'employee';

export interface UserProfile {
  id: string;
  company_id: string;
  company_name: string;
  email: string;
  full_name: string;
  role: UserRole;
  department?: string | null;
  job_title?: string | null;
  is_active: boolean;
  permitted_mailbox_ids: string[];
}

export interface EmailClassification {
  id: string;
  model_used: string;
  product_category: string;
  email_category: string;
  purpose_labels: string[];
  intent?: string | null;
  priority: 'Urgent' | 'High' | 'Normal' | 'Low';
  customer_name?: string | null;
  company_name?: string | null;
  product_name?: string | null;
  quantity?: string | null;
  specifications: string[];
  delivery_location?: string | null;
  requested_delivery_date?: string | null;
  budget?: string | null;
  customer_requirements?: string | null;
  recommended_action?: string | null;
  confidence: number;
  requires_human_review: boolean;
  acknowledgement_required: boolean;
  is_manual_override: boolean;
  error_message?: string | null;
}

export interface EmailAttachment {
  id: string;
  filename: string;
  content_type: string;
  file_size_bytes: number;
  scan_status: string;
  has_extracted_text: boolean;
  created_at: string;
}

export interface EmailReply {
  id: string;
  email_id: string;
  employee_id?: string | null;
  reply_type: string;
  status: string;
  recipient_email: string;
  cc_emails: string[];
  subject: string;
  body_text: string;
  ai_generated: boolean;
  smtp_response?: string | null;
  failure_reason?: string | null;
  sent_at?: string | null;
  created_at: string;
}

export interface InternalNote {
  id: string;
  author_employee_id: string;
  author_name?: string | null;
  note_text: string;
  created_at: string;
}

export interface EmailListItem {
  id: string;
  email_account_id: string;
  thread_id?: string | null;
  customer_id?: string | null;
  assigned_employee_id?: string | null;
  assigned_employee_name?: string | null;
  message_id: string;
  direction: 'inbound' | 'outbound';
  sender_name?: string | null;
  sender_email: string;
  subject: string;
  snippet?: string | null;
  received_at: string;
  product_category?: string | null;
  email_purpose?: string | null;
  purpose_labels: string[];
  priority: 'Urgent' | 'High' | 'Normal' | 'Low';
  status: string;
  ai_status: string;
  ack_status: string;
  is_read: boolean;
  is_important: boolean;
  is_archived: boolean;
  is_spam: boolean;
  requires_human_review: boolean;
  attachment_count: number;
}

export interface EmailListResponse {
  items: EmailListItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface CustomerSummary {
  id: string;
  email: string;
  full_name?: string | null;
  company_name?: string | null;
  phone?: string | null;
  country?: string | null;
  total_emails: number;
  first_contact_at?: string | null;
  last_contact_at?: string | null;
  assigned_employee_id?: string | null;
  notes?: string | null;
}

export interface ThreadMessage {
  id: string;
  direction: string;
  sender_name?: string | null;
  sender_email: string;
  subject: string;
  body_text: string;
  received_at: string;
}

export interface EmailDetail extends EmailListItem {
  company_id: string;
  in_reply_to?: string | null;
  recipient_emails: string[];
  cc_emails: string[];
  body_text: string;
  body_html_sanitized?: string | null;
  ack_sent_at?: string | null;
  ack_error?: string | null;
  classification?: EmailClassification | null;
  customer?: CustomerSummary | null;
  attachments: EmailAttachment[];
  replies: EmailReply[];
  thread_messages: ThreadMessage[];
  internal_notes: InternalNote[];
}

export interface EmailAccount {
  id: string;
  company_id: string;
  account_name: string;
  provider: 'gmail' | 'microsoft_365' | 'custom_imap';
  email_address: string;
  sender_name: string;
  sender_email: string;
  imap_host: string;
  imap_port: number;
  imap_security: string;
  imap_username: string;
  imap_folder: string;
  imap_idle_supported: boolean;
  smtp_host: string;
  smtp_port: number;
  smtp_security: string;
  smtp_auth_method: string;
  smtp_username: string;
  has_credentials: boolean;
  gmail_send_connected: boolean;
  polling_interval_seconds: number;
  last_uid_synced: number;
  last_synced_at?: string | null;
  connection_status: string;
  last_error?: string | null;
  is_active: boolean;
  created_at: string;
}

export interface CategoryItem {
  id: string;
  name: string;
  slug: string;
  category_type: 'product' | 'purpose';
  description?: string | null;
  color: string;
  is_system_default: boolean;
  is_active: boolean;
  auto_ack_enabled: boolean;
  sort_order: number;
}

export interface QuotationRequest {
  id: string;
  company_id: string;
  email_id: string;
  customer_id?: string | null;
  customer_name?: string | null;
  customer_email?: string | null;
  customer_company?: string | null;
  assigned_employee_id?: string | null;
  reference_number: string;
  product_name?: string | null;
  product_category?: string | null;
  quantity?: string | null;
  specifications: string[];
  delivery_location?: string | null;
  requested_delivery_date?: string | null;
  additional_requirements?: string | null;
  unit_price?: number | null;
  currency: string;
  total_price?: number | null;
  commercial_terms?: string | null;
  lead_time?: string | null;
  validity_days: number;
  quotation_draft?: string | null;
  status: string;
  approved_at?: string | null;
  sent_at?: string | null;
  created_at: string;
}

export interface EmployeeItem {
  id: string;
  company_id: string;
  full_name: string;
  email: string;
  role: UserRole;
  department?: string | null;
  phone?: string | null;
  job_title?: string | null;
  is_active: boolean;
  max_active_enquiries: number;
  permitted_mailbox_ids: string[];
  assigned_count: number;
  pending_count: number;
  resolved_count: number;
  urgent_count: number;
  avg_response_minutes?: number | null;
  created_at: string;
}

export interface EmailTemplateItem {
  id: string;
  name: string;
  slug: string;
  template_type: string;
  category_match?: string | null;
  purpose_match?: string | null;
  subject_template: string;
  body_template: string;
  is_default: boolean;
  is_active: boolean;
  updated_at: string;
}

export interface AutomationRuleItem {
  id: string;
  name: string;
  description?: string | null;
  is_active: boolean;
  priority_order: number;
  match_product_category?: string | null;
  match_email_purpose?: string | null;
  match_priority?: string | null;
  send_acknowledgement: boolean;
  template_id?: string | null;
  auto_assign_employee_id?: string | null;
  require_human_review: boolean;
  escalate_if_urgent: boolean;
}

export interface CompanySettings {
  id: string;
  name: string;
  slug: string;
  logo_url?: string | null;
  address?: string | null;
  website?: string | null;
  contact_email?: string | null;
  contact_phone?: string | null;
  default_signature?: string | null;
  has_openrouter_api_key: boolean;
  openrouter_api_key_masked: string;
  ai_model: string;
  ai_temperature: number;
  ai_max_tokens: number;
  ai_confidence_threshold: number;
  ai_classification_enabled: boolean;
  ai_reply_enabled: boolean;
  auto_acknowledgement_enabled: boolean;
  spam_protection_enabled: boolean;
  duplicate_protection_enabled: boolean;
  human_approval_required: boolean;
  ack_sender_display_name: string;
}

export interface AnalyticsOverview {
  total_emails: number;
  new_emails: number;
  unread_emails: number;
  ai_classified_emails: number;
  pending_replies: number;
  acknowledgements_sent: number;
  urgent_emails: number;
  resolved_enquiries: number;
  recent_activity: Array<{
    id: string;
    event_type: string;
    level: string;
    message: string;
    created_at: string;
  }>;
}

export interface SystemHealth {
  database_status: string;
  redis_status: string;
  celery_worker_status: string;
  ai_service_status: string;
  supabase_configured: boolean;
  email_accounts_summary: Array<{
    id: string;
    email_address: string;
    provider: string;
    connection_status: string;
    last_synced_at?: string | null;
    last_error?: string | null;
  }>;
  last_successful_sync?: string | null;
  last_successful_acknowledgement?: string | null;
  recent_errors: Array<{
    id: string;
    event_type: string;
    message: string;
    created_at: string;
  }>;
}

export interface ProductCatalogItem {
  id: string;
  sku: string;
  name: string;
  category: string;
  specifications?: string | null;
  unit: string;
  verified_unit_price?: number | null;
  currency: string;
  moq?: number | null;
  in_stock: boolean;
  availability_status: 'in_stock' | 'low_stock' | 'out_of_stock' | 'made_to_order';
  stock_quantity?: number | null;
  lead_time?: string | null;
  is_active: boolean;
}

export interface RecommendedReplyResponse {
  subject: string;
  body_text: string;
  source: string;
  summary: string;
  matched_products: Array<
    Omit<ProductCatalogItem, 'is_active'> & {
      availability_label: string;
    }
  >;
}
