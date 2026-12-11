import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { CheckCircle2, FileText, Send, Sparkles } from 'lucide-react';
import { apiRequest } from '@/services/api';
import { useToast } from '@/contexts/ToastContext';
import type { QuotationRequest } from '@/types';
import { Badge, Button, Card, EmptyState, Input, Select, Skeleton, Textarea } from '@/components/ui';

export function QuotationsPage() {
  const { pushToast } = useToast();
  const queryClient = useQueryClient();
  const [selected, setSelected] = useState<QuotationRequest | null>(null);
  const [unitPrice, setUnitPrice] = useState('');
  const [totalPrice, setTotalPrice] = useState('');
  const [currency, setCurrency] = useState('USD');
  const [leadTime, setLeadTime] = useState('');
  const [commercialTerms, setCommercialTerms] = useState('');
  const [draftText, setDraftText] = useState('');

  const { data: quotations = [], isLoading } = useQuery({
    queryKey: ['quotations'],
    queryFn: () => apiRequest<QuotationRequest[]>('/quotations'),
    refetchInterval: 5000,
  });

  const selectQuotation = (q: QuotationRequest) => {
    setSelected(q);
    setUnitPrice(q.unit_price != null ? String(q.unit_price) : '');
    setTotalPrice(q.total_price != null ? String(q.total_price) : '');
    setCurrency(q.currency || 'USD');
    setLeadTime(q.lead_time || '');
    setCommercialTerms(q.commercial_terms || '');
    setDraftText(q.quotation_draft || '');
  };

  const savePricingMutation = useMutation({
    mutationFn: () =>
      apiRequest<QuotationRequest>(`/quotations/${selected!.id}`, {
        method: 'PATCH',
        body: JSON.stringify({
          unit_price: unitPrice ? Number(unitPrice) : null,
          total_price: totalPrice ? Number(totalPrice) : null,
          currency,
          lead_time: leadTime || null,
          commercial_terms: commercialTerms || null,
          quotation_draft: draftText || null,
          status: selected!.status === 'pending_review' ? 'in_preparation' : selected!.status,
        }),
      }),
    onSuccess: (updated) => {
      setSelected(updated);
      pushToast('success', 'Verified quotation details saved');
      void queryClient.invalidateQueries({ queryKey: ['quotations'] });
    },
    onError: (err) => pushToast('error', 'Save failed', err instanceof Error ? err.message : undefined),
  });

  const generateDraftMutation = useMutation({
    mutationFn: async () => {
      await apiRequest(`/quotations/${selected!.id}`, {
        method: 'PATCH',
        body: JSON.stringify({
          unit_price: unitPrice ? Number(unitPrice) : null,
          total_price: totalPrice ? Number(totalPrice) : null,
          currency,
          lead_time: leadTime || null,
          commercial_terms: commercialTerms || null,
        }),
      });
      return apiRequest<QuotationRequest>(`/quotations/${selected!.id}/generate-draft`, { method: 'POST' });
    },
    onSuccess: (updated) => {
      setSelected(updated);
      setDraftText(updated.quotation_draft || '');
      pushToast('success', 'Quotation draft generated from verified figures');
      void queryClient.invalidateQueries({ queryKey: ['quotations'] });
    },
    onError: (err) => pushToast('error', 'Could not generate draft', err instanceof Error ? err.message : undefined),
  });

  const sendQuotationMutation = useMutation({
    mutationFn: async () => {
      await apiRequest(`/quotations/${selected!.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ quotation_draft: draftText, status: 'approved' }),
      });
      return apiRequest<QuotationRequest>(`/quotations/${selected!.id}/send`, { method: 'POST' });
    },
    onSuccess: (updated) => {
      setSelected(updated);
      pushToast('success', 'Approved quotation sent via SMTP');
      void queryClient.invalidateQueries({ queryKey: ['quotations'] });
    },
    onError: (err) => pushToast('error', 'Send failed', err instanceof Error ? err.message : undefined),
  });

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Quotation Requests</h1>
        <p className="text-sm text-slate-500">
          Review AI-extracted RFQs, enter verified commercial pricing, and approve formal quotations before sending.
        </p>
      </div>

      {isLoading ? (
        <Skeleton className="h-64" />
      ) : quotations.length === 0 ? (
        <EmptyState
          title="No quotation requests yet"
          description="Incoming emails classified as Quotation Request automatically appear here with extracted quantities & specs."
        />
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="lg:col-span-5 space-y-3">
            {quotations.map((q) => (
              <Card
                key={q.id}
                className={`p-4 cursor-pointer transition hover:border-teal-500 ${
                  selected?.id === q.id ? 'border-teal-600 ring-1 ring-teal-500/40' : ''
                }`}
              >
                <button className="w-full text-left" onClick={() => selectQuotation(q)}>
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-teal-700 dark:text-teal-400">{q.reference_number}</span>
                    <Badge tone={q.status === 'sent' ? 'green' : q.status === 'draft_ready' ? 'blue' : 'orange'}>
                      {q.status}
                    </Badge>
                  </div>
                  <p className="mt-1 font-semibold text-sm text-slate-900 dark:text-white">
                    {q.product_name || q.product_category || 'Industrial Quotation'}
                  </p>
                  <p className="text-xs text-slate-500">
                    {q.customer_name || q.customer_email} • Qty: {q.quantity || 'Unspecified'}
                  </p>
                  {q.delivery_location && (
                    <p className="mt-1 text-xs text-slate-400">Delivery: {q.delivery_location}</p>
                  )}
                </button>
              </Card>
            ))}
          </div>

          <div className="lg:col-span-7">
            {!selected ? (
              <Card className="p-8 text-center text-sm text-slate-500">
                Select a quotation request on the left to enter verified pricing and prepare a commercial quote.
              </Card>
            ) : (
              <Card className="p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3 dark:border-slate-800">
                  <div>
                    <h2 className="text-base font-bold text-slate-900 dark:text-white">
                      {selected.reference_number} – {selected.product_name || selected.product_category}
                    </h2>
                    <p className="text-xs text-slate-500">
                      Customer: {selected.customer_name || 'Unknown'} ({selected.customer_email})
                    </p>
                  </div>
                  <Link
                    to={`/inbox/${selected.email_id}`}
                    className="text-xs font-medium text-teal-600 hover:underline"
                  >
                    Open Source Email →
                  </Link>
                </div>

                <div className="rounded-lg bg-slate-50 p-3 text-xs space-y-1 dark:bg-slate-800/60">
                  <p>
                    <strong>Quantity:</strong> {selected.quantity || 'Not specified'}
                  </p>
                  <p>
                    <strong>Specifications:</strong>{' '}
                    {selected.specifications.length > 0 ? selected.specifications.join(', ') : 'None extracted'}
                  </p>
                  <p>
                    <strong>Delivery Location:</strong> {selected.delivery_location || 'Not specified'}
                  </p>
                  <p>
                    <strong>Customer Notes:</strong> {selected.additional_requirements || '—'}
                  </p>
                </div>

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                  <div>
                    <label className="text-xs font-medium text-slate-600 dark:text-slate-300">Currency</label>
                    <Select className="mt-1" value={currency} onChange={(e) => setCurrency(e.target.value)}>
                      <option value="USD">USD</option>
                      <option value="EUR">EUR</option>
                      <option value="GBP">GBP</option>
                      <option value="INR">INR</option>
                      <option value="AED">AED</option>
                    </Select>
                  </div>
                  <div>
                    <label className="text-xs font-medium text-slate-600 dark:text-slate-300">Verified Unit Price</label>
                    <Input
                      className="mt-1"
                      type="number"
                      step="0.01"
                      placeholder="0.00"
                      value={unitPrice}
                      onChange={(e) => setUnitPrice(e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="text-xs font-medium text-slate-600 dark:text-slate-300">Verified Total Price</label>
                    <Input
                      className="mt-1"
                      type="number"
                      step="0.01"
                      placeholder="0.00"
                      value={totalPrice}
                      onChange={(e) => setTotalPrice(e.target.value)}
                    />
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div>
                    <label className="text-xs font-medium text-slate-600 dark:text-slate-300">Lead Time</label>
                    <Input
                      className="mt-1"
                      placeholder="e.g. 14 business days ex-works"
                      value={leadTime}
                      onChange={(e) => setLeadTime(e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="text-xs font-medium text-slate-600 dark:text-slate-300">Commercial Terms</label>
                    <Input
                      className="mt-1"
                      placeholder="e.g. 50% advance, 50% prior to dispatch, FOB"
                      value={commercialTerms}
                      onChange={(e) => setCommercialTerms(e.target.value)}
                    />
                  </div>
                </div>

                <div className="flex flex-wrap gap-2">
                  <Button variant="outline" size="sm" onClick={() => savePricingMutation.mutate()}>
                    <FileText className="h-3.5 w-3.5" /> Save Commercial Details
                  </Button>
                  <Button variant="secondary" size="sm" onClick={() => generateDraftMutation.mutate()}>
                    <Sparkles className="h-3.5 w-3.5" /> Generate Quotation Draft
                  </Button>
                </div>

                <div>
                  <label className="text-xs font-medium text-slate-600 dark:text-slate-300">Quotation Email Draft</label>
                  <Textarea
                    className="mt-1"
                    rows={9}
                    value={draftText}
                    onChange={(e) => setDraftText(e.target.value)}
                    placeholder="Enter verified prices above and click 'Generate Quotation Draft'..."
                  />
                </div>

                <div className="flex items-center justify-between pt-1">
                  <span className="text-xs text-slate-500 flex items-center gap-1">
                    <CheckCircle2 className="h-3.5 w-3.5 text-teal-600" />
                    Quotations require explicit employee approval before sending.
                  </span>
                  <Button
                    disabled={!draftText.trim() || sendQuotationMutation.isPending}
                    onClick={() => sendQuotationMutation.mutate()}
                  >
                    <Send className="h-4 w-4" />
                    {sendQuotationMutation.isPending ? 'Sending...' : 'Approve & Send Quotation'}
                  </Button>
                </div>
              </Card>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
