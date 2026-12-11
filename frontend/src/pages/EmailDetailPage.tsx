import React, { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  Archive,
  ArrowLeft,
  Bot,
  CheckCircle2,
  Download,
  Package,
  RefreshCw,
  Save,
  Send,
  Sparkles,
  UserCheck,
} from 'lucide-react';
import { apiRequest, downloadAttachmentFile } from '@/services/api';
import { useAuth } from '@/contexts/AuthContext';
import { useToast } from '@/contexts/ToastContext';
import type { CategoryItem, EmailDetail, EmployeeItem, RecommendedReplyResponse } from '@/types';
import {
  AckBadge,
  Badge,
  Button,
  Card,
  PriorityBadge,
  Select,
  Skeleton,
  Textarea,
  Input,
} from '@/components/ui';

export function EmailDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { user } = useAuth();
  const { pushToast } = useToast();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [replySubject, setReplySubject] = useState('');
  const [replyBody, setReplyBody] = useState('');
  const [activeReplyId, setActiveReplyId] = useState<string | undefined>(undefined);
  const [missingQuestions, setMissingQuestions] = useState<string[]>([]);
  const [verifiedPricingNote, setVerifiedPricingNote] = useState('');
  const [noteText, setNoteText] = useState('');
  const [selectedAssignee, setSelectedAssignee] = useState('');

  const { data: email, isLoading } = useQuery({
    queryKey: ['email', id],
    queryFn: () => apiRequest<EmailDetail>(`/emails/${id}`),
    enabled: Boolean(id),
  });

  const { data: categories = [] } = useQuery({
    queryKey: ['categories'],
    queryFn: () => apiRequest<CategoryItem[]>('/categories'),
  });

  const { data: employees = [] } = useQuery({
    queryKey: ['employees'],
    queryFn: () => apiRequest<EmployeeItem[]>('/employees'),
  });

  const { data: recommendation, isLoading: loadingRec } = useQuery({
    queryKey: ['email-recommendation', id],
    queryFn: () => apiRequest<RecommendedReplyResponse>(`/ai/recommend-reply/${id}`),
    enabled: Boolean(id),
  });

  const aiEnhanceRecMutation = useMutation({
    mutationFn: () => apiRequest<RecommendedReplyResponse>(`/ai/recommend-reply/${id}?use_ai=true`),
    onSuccess: (res) => {
      setReplySubject(res.subject);
      setReplyBody(res.body_text);
      pushToast('success', 'AI catalog recommendation loaded into composer');
    },
    onError: (err) => pushToast('error', 'AI enhancement failed', err instanceof Error ? err.message : undefined),
  });

  useEffect(() => {
    if (email) {
      if (!email.is_read) {
        void apiRequest(`/emails/${email.id}/read`, { method: 'POST', body: JSON.stringify({ is_read: true }) });
      }
      setReplySubject((prev) => prev || `Re: ${email.subject}`);
      setSelectedAssignee(email.assigned_employee_id || '');
      const latestDraft = email.replies.find((r) => r.status === 'draft');
      if (latestDraft && !replyBody) {
        setReplySubject(latestDraft.subject);
        setReplyBody(latestDraft.body_text);
        setActiveReplyId(latestDraft.id);
      }
    }
  }, [email]);

  const invalidateEmail = () => {
    void queryClient.invalidateQueries({ queryKey: ['email', id] });
    void queryClient.invalidateQueries({ queryKey: ['emails'] });
  };

  const updateMetaMutation = useMutation({
    mutationFn: (payload: Record<string, unknown>) =>
      apiRequest(`/emails/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
    onSuccess: () => {
      pushToast('success', 'Email metadata updated');
      invalidateEmail();
    },
    onError: (err) => pushToast('error', 'Update failed', err instanceof Error ? err.message : undefined),
  });

  const reclassifyMutation = useMutation({
    mutationFn: () => apiRequest(`/ai/classify/${id}`, { method: 'POST' }),
    onSuccess: () => {
      pushToast('success', 'AI classification completed');
      invalidateEmail();
    },
    onError: (err) => pushToast('error', 'Classification failed', err instanceof Error ? err.message : undefined),
  });

  const generateReplyMutation = useMutation({
    mutationFn: () =>
      apiRequest<{ reply_id: string; subject: string; body_text: string; missing_info_questions: string[] }>(
        `/ai/generate-reply/${id}`,
        {
          method: 'POST',
          body: JSON.stringify({ tone: 'professional', verified_pricing_note: verifiedPricingNote || null }),
        }
      ),
    onSuccess: (res) => {
      setActiveReplyId(res.reply_id);
      setReplySubject(res.subject);
      setReplyBody(res.body_text);
      setMissingQuestions(res.missing_info_questions || []);
      pushToast('success', 'AI draft generated', 'Review and edit before sending');
      invalidateEmail();
    },
    onError: (err) => pushToast('error', 'AI reply failed', err instanceof Error ? err.message : undefined),
  });

  const refineReplyMutation = useMutation({
    mutationFn: (mode: 'regenerate' | 'shorter' | 'more_professional') =>
      apiRequest<{ reply_id: string; subject: string; body_text: string; missing_info_questions: string[] }>(
        `/ai/regenerate-reply/${id}`,
        {
          method: 'POST',
          body: JSON.stringify({ current_draft: replyBody, mode }),
        }
      ),
    onSuccess: (res) => {
      setActiveReplyId(res.reply_id);
      setReplySubject(res.subject);
      setReplyBody(res.body_text);
      setMissingQuestions(res.missing_info_questions || []);
      pushToast('success', 'Draft updated');
    },
    onError: (err) => pushToast('error', 'Refinement failed', err instanceof Error ? err.message : undefined),
  });

  const saveDraftMutation = useMutation({
    mutationFn: () =>
      apiRequest<{ id: string }>('/replies/draft', {
        method: 'POST',
        body: JSON.stringify({
          email_id: id,
          reply_id: activeReplyId,
          subject: replySubject,
          body_text: replyBody,
        }),
      }),
    onSuccess: (res) => {
      setActiveReplyId(res.id);
      pushToast('success', 'Draft saved');
      invalidateEmail();
    },
  });

  const sendReplyMutation = useMutation({
    mutationFn: () =>
      apiRequest('/replies/send', {
        method: 'POST',
        body: JSON.stringify({
          email_id: id,
          reply_id: activeReplyId,
          subject: replySubject,
          body_text: replyBody,
          reply_type: 'employee_reply',
          explicit_approval: true,
        }),
      }),
    onSuccess: () => {
      pushToast('success', 'Reply sent via SMTP');
      setReplyBody('');
      setActiveReplyId(undefined);
      invalidateEmail();
    },
    onError: (err) => pushToast('error', 'SMTP Send Failed', err instanceof Error ? err.message : undefined),
  });

  const assignMutation = useMutation({
    mutationFn: (escalate: boolean) =>
      apiRequest(`/emails/${id}/assign`, {
        method: 'POST',
        body: JSON.stringify({ employee_id: selectedAssignee, escalate }),
      }),
    onSuccess: () => {
      pushToast('success', 'Assignment updated');
      invalidateEmail();
    },
    onError: (err) => pushToast('error', 'Assignment failed', err instanceof Error ? err.message : undefined),
  });

  const resolveMutation = useMutation({
    mutationFn: () => apiRequest(`/emails/${id}/resolve`, { method: 'POST' }),
    onSuccess: () => {
      pushToast('success', 'Enquiry marked as resolved');
      invalidateEmail();
    },
  });

  const retryAckMutation = useMutation({
    mutationFn: () => apiRequest(`/emails/${id}/retry-acknowledgement`, { method: 'POST' }),
    onSuccess: () => {
      pushToast('success', 'Acknowledgement processed');
      invalidateEmail();
    },
    onError: (err) => pushToast('error', 'Acknowledgement retry failed', err instanceof Error ? err.message : undefined),
  });

  const addNoteMutation = useMutation({
    mutationFn: () =>
      apiRequest(`/emails/${id}/notes`, {
        method: 'POST',
        body: JSON.stringify({ note_text: noteText }),
      }),
    onSuccess: () => {
      setNoteText('');
      pushToast('success', 'Internal note added');
      invalidateEmail();
    },
  });

  if (isLoading || !email) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-96" />
      </div>
    );
  }

  const productCats = categories.filter((c) => c.category_type === 'product');
  const purposeCats = categories.filter((c) => c.category_type === 'purpose');

  return (
    <div className="space-y-5">
      {/* Header Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Button variant="outline" size="sm" onClick={() => navigate('/inbox')}>
            <ArrowLeft className="h-4 w-4" /> Back
          </Button>
          <div>
            <h1 className="text-lg font-bold text-slate-900 dark:text-white">{email.subject}</h1>
            <p className="text-xs text-slate-500">
              From {email.sender_name || email.sender_email} &lt;{email.sender_email}&gt; •{' '}
              {new Date(email.received_at).toLocaleString()}
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <PriorityBadge priority={email.priority} />
          <AckBadge status={email.ack_status} />
          <Badge tone={email.status === 'resolved' ? 'green' : 'blue'}>{email.status}</Badge>
          {email.status !== 'resolved' && (
            <Button size="sm" variant="secondary" onClick={() => resolveMutation.mutate()}>
              <CheckCircle2 className="h-4 w-4" /> Mark Resolved
            </Button>
          )}
          <Button
            size="sm"
            variant="outline"
            onClick={() => updateMetaMutation.mutate({ status: 'archived' })}
          >
            <Archive className="h-4 w-4" /> Archive
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Main Column: Email Content + Conversation + Reply Panel */}
        <div className="lg:col-span-8 space-y-5">
          {/* Original Email */}
          <Card className="p-5 space-y-4">
            <div className="whitespace-pre-wrap text-sm leading-relaxed text-slate-800 dark:text-slate-200">
              {email.body_text || '(Empty message body)'}
            </div>

            {email.attachments.length > 0 && (
              <div className="border-t border-slate-200 pt-4 dark:border-slate-800">
                <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Attachments ({email.attachments.length})
                </p>
                <div className="flex flex-wrap gap-2">
                  {email.attachments.map((att) => (
                    <button
                      key={att.id}
                      onClick={() => void downloadAttachmentFile(email.id, att.id, att.filename)}
                      className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                    >
                      <Download className="h-3.5 w-3.5 text-teal-600" />
                      <span>{att.filename}</span>
                      <span className="text-slate-400">({Math.max(1, Math.round(att.file_size_bytes / 1024))} KB)</span>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </Card>

          {/* Thread History */}
          {email.thread_messages.length > 1 && (
            <Card className="p-5">
              <h2 className="mb-3 text-sm font-semibold text-slate-900 dark:text-white">
                Conversation Thread ({email.thread_messages.length})
              </h2>
              <div className="space-y-3">
                {email.thread_messages.map((m) => (
                  <div
                    key={m.id}
                    className="rounded-lg border border-slate-200 bg-slate-50/70 p-3 text-xs dark:border-slate-800 dark:bg-slate-950"
                  >
                    <div className="flex items-center justify-between font-medium text-slate-700 dark:text-slate-300">
                      <span>
                        [{m.direction.toUpperCase()}] {m.sender_name || m.sender_email}
                      </span>
                      <span className="text-slate-400">{new Date(m.received_at).toLocaleString()}</span>
                    </div>
                    <p className="mt-1.5 whitespace-pre-wrap text-slate-600 dark:text-slate-400">{m.body_text}</p>
                  </div>
                ))}
              </div>
            </Card>
          )}

          {/* Catalog Availability & Recommended Reply Panel */}
          {!loadingRec && recommendation && (
            <Card className="border-teal-200 bg-teal-50/30 p-5 space-y-3 dark:border-teal-900 dark:bg-teal-950/20">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Package className="h-4 w-4 text-teal-600" />
                  <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
                    Catalog Availability & Recommended Reply
                  </h2>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => {
                      setReplySubject(recommendation.subject);
                      setReplyBody(recommendation.body_text);
                      pushToast('success', 'Recommended reply loaded into composer');
                    }}
                  >
                    Use Recommended Reply
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={aiEnhanceRecMutation.isPending}
                    onClick={() => aiEnhanceRecMutation.mutate()}
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                    {aiEnhanceRecMutation.isPending ? 'Enhancing...' : 'AI Tailor with Catalog'}
                  </Button>
                </div>
              </div>

              <p className="text-xs text-slate-600 dark:text-slate-300">{recommendation.summary}</p>

              {recommendation.matched_products.length > 0 ? (
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {recommendation.matched_products.slice(0, 4).map((p) => (
                    <div
                      key={p.id}
                      className="rounded-lg border border-slate-200 bg-white p-2.5 text-xs dark:border-slate-800 dark:bg-slate-900"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-slate-900 dark:text-white truncate">{p.name}</span>
                        <Badge
                          tone={
                            p.availability_status === 'in_stock'
                              ? 'green'
                              : p.availability_status === 'low_stock'
                                ? 'orange'
                                : p.availability_status === 'out_of_stock'
                                  ? 'red'
                                  : 'blue'
                          }
                        >
                          {p.availability_label}
                        </Badge>
                      </div>
                      <p className="mt-0.5 text-slate-500">
                        SKU: {p.sku}
                        {p.stock_quantity != null ? ` • Qty: ${p.stock_quantity} ${p.unit}` : ''}
                        {p.verified_unit_price != null
                          ? ` • ${p.currency} ${p.verified_unit_price.toFixed(2)}/${p.unit}`
                          : ''}
                      </p>
                      {p.lead_time && <p className="text-slate-400">Lead time: {p.lead_time}</p>}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-500">
                  No catalog products matched yet.{' '}
                  <Link to="/catalog" className="text-teal-600 font-medium hover:underline">
                    Add products & availability →
                  </Link>
                </p>
              )}
            </Card>
          )}

          {/* AI Reply Panel */}
          <Card className="p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-teal-600" />
                <h2 className="text-base font-semibold text-slate-900 dark:text-white">Reply Assistant</h2>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={generateReplyMutation.isPending}
                  onClick={() => generateReplyMutation.mutate()}
                >
                  <Bot className="h-3.5 w-3.5" />
                  {generateReplyMutation.isPending ? 'Generating...' : 'Generate AI Reply'}
                </Button>
                {replyBody && (
                  <>
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={refineReplyMutation.isPending}
                      onClick={() => refineReplyMutation.mutate('regenerate')}
                    >
                      Regenerate
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={refineReplyMutation.isPending}
                      onClick={() => refineReplyMutation.mutate('shorter')}
                    >
                      Shorter
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={refineReplyMutation.isPending}
                      onClick={() => refineReplyMutation.mutate('more_professional')}
                    >
                      More Professional
                    </Button>
                  </>
                )}
              </div>
            </div>

            <Input
              placeholder="Optional verified pricing or stock note for AI (e.g. $10.85/kg FOB, 2-week lead time)"
              value={verifiedPricingNote}
              onChange={(e) => setVerifiedPricingNote(e.target.value)}
            />

            {missingQuestions.length > 0 && (
              <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-200">
                <p className="font-semibold">Employee Verification Needed Before Sending:</p>
                <ul className="mt-1 list-disc pl-4 space-y-0.5">
                  {missingQuestions.map((q, idx) => (
                    <li key={idx}>{q}</li>
                  ))}
                </ul>
              </div>
            )}

            <div className="space-y-2.5">
              <Input value={replySubject} onChange={(e) => setReplySubject(e.target.value)} placeholder="Reply subject" />
              <Textarea
                rows={8}
                value={replyBody}
                onChange={(e) => setReplyBody(e.target.value)}
                placeholder="Write or generate a response. Human approval is required before sending..."
              />
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2">
              <Button
                variant="outline"
                disabled={!replyBody.trim() || saveDraftMutation.isPending}
                onClick={() => saveDraftMutation.mutate()}
              >
                <Save className="h-4 w-4" /> Save Draft
              </Button>
              <Button
                variant="primary"
                disabled={!replyBody.trim() || sendReplyMutation.isPending}
                onClick={() => sendReplyMutation.mutate()}
              >
                <Send className="h-4 w-4" />
                {sendReplyMutation.isPending ? 'Sending...' : 'Approve & Send Reply'}
              </Button>
            </div>
          </Card>

          {/* Acknowledgement & Reply Logs */}
          {email.replies.length > 0 && (
            <Card className="p-5">
              <h3 className="mb-3 text-sm font-semibold text-slate-900 dark:text-white">Reply & Acknowledgement History</h3>
              <div className="space-y-3">
                {email.replies.map((r) => (
                  <div key={r.id} className="rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <Badge tone="teal">{r.reply_type}</Badge>
                        <Badge tone={r.status === 'sent' ? 'green' : r.status === 'failed' ? 'red' : 'orange'}>
                          {r.status}
                        </Badge>
                      </div>
                      <span className="text-slate-400">{new Date(r.sent_at || r.created_at).toLocaleString()}</span>
                    </div>
                    <p className="mt-1.5 font-medium text-slate-800 dark:text-slate-200">{r.subject}</p>
                    <p className="mt-1 whitespace-pre-wrap text-slate-600 dark:text-slate-400">{r.body_text}</p>
                    {r.failure_reason && <p className="mt-1.5 text-red-600">Error: {r.failure_reason}</p>}
                  </div>
                ))}
              </div>
            </Card>
          )}
        </div>

        {/* Right Sidebar: AI Analysis, Customer Info, Management Actions, Notes */}
        <div className="lg:col-span-4 space-y-5">
          {/* AI Analysis Panel */}
          <Card className="p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-900 dark:text-white">AI Classification & Extraction</h2>
              <Button size="sm" variant="outline" onClick={() => reclassifyMutation.mutate()}>
                <RefreshCw className="h-3.5 w-3.5" /> Re-run
              </Button>
            </div>

            {email.ai_status === 'failed' && (
              <div className="rounded-lg border border-red-200 bg-red-50 p-2.5 text-xs text-red-700">
                AI classification failed: {email.classification?.error_message || 'Retry when OpenRouter is configured.'}
              </div>
            )}

            {email.ack_status === 'failed' && (
              <div className="rounded-lg border border-red-200 bg-red-50 p-2.5 text-xs text-red-700 space-y-2">
                <p>Acknowledgement SMTP failed: {email.ack_error}</p>
                <Button size="sm" variant="outline" onClick={() => retryAckMutation.mutate()}>
                  Retry Acknowledgement
                </Button>
              </div>
            )}

            <div className="space-y-2 text-xs">
              <div>
                <label className="text-slate-500">Product Category</label>
                <Select
                  className="mt-1"
                  value={email.product_category || ''}
                  onChange={(e) => updateMetaMutation.mutate({ product_category: e.target.value })}
                >
                  <option value="">Select category</option>
                  {productCats.map((c) => (
                    <option key={c.id} value={c.name}>
                      {c.name}
                    </option>
                  ))}
                </Select>
              </div>

              <div>
                <label className="text-slate-500">Email Purpose</label>
                <Select
                  className="mt-1"
                  value={email.email_purpose || ''}
                  onChange={(e) => updateMetaMutation.mutate({ email_purpose: e.target.value })}
                >
                  <option value="">Select purpose</option>
                  {purposeCats.map((c) => (
                    <option key={c.id} value={c.name}>
                      {c.name}
                    </option>
                  ))}
                </Select>
              </div>

              <div>
                <label className="text-slate-500">Priority</label>
                <Select
                  className="mt-1"
                  value={email.priority}
                  onChange={(e) => updateMetaMutation.mutate({ priority: e.target.value })}
                >
                  <option value="Urgent">Urgent</option>
                  <option value="High">High</option>
                  <option value="Normal">Normal</option>
                  <option value="Low">Low</option>
                </Select>
              </div>
            </div>

            {email.classification && (
              <div className="space-y-2 border-t border-slate-100 pt-3 text-xs dark:border-slate-800">
                <div className="flex justify-between">
                  <span className="text-slate-500">Confidence</span>
                  <span className="font-semibold">{Math.round(email.classification.confidence * 100)}%</span>
                </div>
                {email.classification.intent && (
                  <div>
                    <span className="text-slate-500">Intent:</span>{' '}
                    <span className="text-slate-800 dark:text-slate-200">{email.classification.intent}</span>
                  </div>
                )}
                {email.classification.product_name && (
                  <div>
                    <span className="text-slate-500">Product:</span> {email.classification.product_name}
                  </div>
                )}
                {email.classification.quantity && (
                  <div>
                    <span className="text-slate-500">Quantity:</span> {email.classification.quantity}
                  </div>
                )}
                {email.classification.delivery_location && (
                  <div>
                    <span className="text-slate-500">Delivery:</span> {email.classification.delivery_location}
                  </div>
                )}
                {email.classification.specifications.length > 0 && (
                  <div>
                    <span className="text-slate-500">Specifications:</span>
                    <div className="mt-1 flex flex-wrap gap-1">
                      {email.classification.specifications.map((s, idx) => (
                        <Badge key={idx}>{s}</Badge>
                      ))}
                    </div>
                  </div>
                )}
                {email.classification.customer_requirements && (
                  <div className="rounded-lg bg-slate-50 p-2.5 dark:bg-slate-800/60">
                    <p className="font-medium text-slate-700 dark:text-slate-300">Extracted Requirements</p>
                    <p className="mt-0.5 text-slate-600 dark:text-slate-400">
                      {email.classification.customer_requirements}
                    </p>
                  </div>
                )}
                {email.classification.recommended_action && (
                  <div className="rounded-lg bg-teal-50/70 p-2.5 text-teal-900 dark:bg-teal-950/40 dark:text-teal-200">
                    <p className="font-medium">Recommended Next Action</p>
                    <p className="mt-0.5">{email.classification.recommended_action}</p>
                  </div>
                )}
              </div>
            )}
          </Card>

          {/* Customer Panel */}
          {email.customer && (
            <Card className="p-5 space-y-2 text-xs">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-slate-900 dark:text-white">Customer Profile</h2>
                <Link to="/customers" className="text-teal-600 hover:underline">
                  View CRM
                </Link>
              </div>
              <p className="font-medium text-slate-900 dark:text-slate-100">
                {email.customer.full_name || 'Unknown Name'}
              </p>
              <p className="text-slate-500">{email.customer.email}</p>
              {email.customer.company_name && <p className="text-slate-700 dark:text-slate-300">{email.customer.company_name}</p>}
              <p className="text-slate-500">Total Emails: {email.customer.total_emails}</p>
            </Card>
          )}

          {/* Assignment Panel (Manager / Admin) */}
          {user?.role !== 'employee' && (
            <Card className="p-5 space-y-3">
              <h2 className="text-sm font-semibold text-slate-900 dark:text-white flex items-center gap-1.5">
                <UserCheck className="h-4 w-4 text-teal-600" /> Employee Assignment
              </h2>
              <Select value={selectedAssignee} onChange={(e) => setSelectedAssignee(e.target.value)}>
                <option value="">Unassigned</option>
                {employees.map((emp) => (
                  <option key={emp.id} value={emp.id}>
                    {emp.full_name} ({emp.role})
                  </option>
                ))}
              </Select>
              <div className="flex gap-2">
                <Button
                  size="sm"
                  className="flex-1"
                  disabled={!selectedAssignee}
                  onClick={() => assignMutation.mutate(false)}
                >
                  Assign
                </Button>
                <Button
                  size="sm"
                  variant="danger"
                  disabled={!selectedAssignee}
                  onClick={() => assignMutation.mutate(true)}
                >
                  Escalate
                </Button>
              </div>
            </Card>
          )}

          {/* Internal Notes */}
          <Card className="p-5 space-y-3">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">Internal Team Notes</h2>
            <Textarea
              rows={2}
              placeholder="Add an internal note (never sent to customer)..."
              value={noteText}
              onChange={(e) => setNoteText(e.target.value)}
            />
            <Button
              size="sm"
              variant="outline"
              disabled={!noteText.trim() || addNoteMutation.isPending}
              onClick={() => addNoteMutation.mutate()}
            >
              Add Internal Note
            </Button>
            <div className="space-y-2 pt-2">
              {email.internal_notes.map((n) => (
                <div key={n.id} className="rounded-lg bg-slate-50 p-2.5 text-xs dark:bg-slate-800/60">
                  <div className="flex justify-between text-slate-500">
                    <span className="font-medium text-slate-700 dark:text-slate-300">{n.author_name || 'Staff'}</span>
                    <span>{new Date(n.created_at).toLocaleDateString()}</span>
                  </div>
                  <p className="mt-1 text-slate-700 dark:text-slate-300">{n.note_text}</p>
                </div>
              ))}
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
