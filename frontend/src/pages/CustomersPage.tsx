import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { GitMerge, Plus, Search } from 'lucide-react';
import { apiRequest } from '@/services/api';
import { useAuth } from '@/contexts/AuthContext';
import { useToast } from '@/contexts/ToastContext';
import type { CustomerSummary } from '@/types';
import { Button, Card, EmptyState, Input, Select, Skeleton, Textarea } from '@/components/ui';

export function CustomersPage() {
  const { user } = useAuth();
  const { pushToast } = useToast();
  const queryClient = useQueryClient();

  const [search, setSearch] = useState('');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [newEmail, setNewEmail] = useState('');
  const [newName, setNewName] = useState('');
  const [newCompany, setNewCompany] = useState('');
  const [newPhone, setNewPhone] = useState('');
  const [mergeTargetId, setMergeTargetId] = useState('');
  const [editNotes, setEditNotes] = useState('');

  const { data: customers = [], isLoading } = useQuery({
    queryKey: ['customers', search],
    queryFn: () =>
      apiRequest<CustomerSummary[]>(
        `/customers${search.trim() ? `?search=${encodeURIComponent(search.trim())}` : ''}`
      ),
  });

  const { data: detail } = useQuery({
    queryKey: ['customer', selectedId],
    queryFn: () =>
      apiRequest<
        CustomerSummary & {
          emails: Array<{ id: string; subject: string; received_at: string; status: string }>;
          quotations: Array<{ id: string; reference_number: string; product_name: string; status: string }>;
        }
      >(`/customers/${selectedId}`),
    enabled: Boolean(selectedId),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiRequest('/customers', {
        method: 'POST',
        body: JSON.stringify({
          email: newEmail,
          full_name: newName || null,
          company_name: newCompany || null,
          phone: newPhone || null,
        }),
      }),
    onSuccess: () => {
      pushToast('success', 'Customer record created');
      setShowCreate(false);
      setNewEmail('');
      setNewName('');
      setNewCompany('');
      setNewPhone('');
      void queryClient.invalidateQueries({ queryKey: ['customers'] });
    },
    onError: (err) => pushToast('error', 'Failed to create customer', err instanceof Error ? err.message : undefined),
  });

  const updateNotesMutation = useMutation({
    mutationFn: () =>
      apiRequest(`/customers/${selectedId}`, {
        method: 'PATCH',
        body: JSON.stringify({ notes: editNotes }),
      }),
    onSuccess: () => {
      pushToast('success', 'Customer notes updated');
      void queryClient.invalidateQueries({ queryKey: ['customer', selectedId] });
      void queryClient.invalidateQueries({ queryKey: ['customers'] });
    },
  });

  const mergeMutation = useMutation({
    mutationFn: () =>
      apiRequest(`/customers/${selectedId}/merge`, {
        method: 'POST',
        body: JSON.stringify({ target_customer_id: mergeTargetId }),
      }),
    onSuccess: () => {
      pushToast('success', 'Customer records merged');
      setSelectedId(mergeTargetId);
      setMergeTargetId('');
      void queryClient.invalidateQueries({ queryKey: ['customers'] });
    },
    onError: (err) => pushToast('error', 'Merge failed', err instanceof Error ? err.message : undefined),
  });

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Customers</h1>
          <p className="text-sm text-slate-500">
            B2B buyer directory automatically updated by verified sender email addresses
          </p>
        </div>
        <Button onClick={() => setShowCreate((v) => !v)}>
          <Plus className="h-4 w-4" /> Add Customer
        </Button>
      </div>

      {showCreate && (
        <Card className="p-4 grid grid-cols-1 gap-3 sm:grid-cols-5 items-end">
          <div>
            <label className="text-xs text-slate-500">Email *</label>
            <Input value={newEmail} onChange={(e) => setNewEmail(e.target.value)} placeholder="buyer@company.com" />
          </div>
          <div>
            <label className="text-xs text-slate-500">Full Name</label>
            <Input value={newName} onChange={(e) => setNewName(e.target.value)} placeholder="Name" />
          </div>
          <div>
            <label className="text-xs text-slate-500">Company</label>
            <Input value={newCompany} onChange={(e) => setNewCompany(e.target.value)} placeholder="Company" />
          </div>
          <div>
            <label className="text-xs text-slate-500">Phone</label>
            <Input value={newPhone} onChange={(e) => setNewPhone(e.target.value)} placeholder="+1..." />
          </div>
          <Button disabled={!newEmail.trim() || createMutation.isPending} onClick={() => createMutation.mutate()}>
            Save Customer
          </Button>
        </Card>
      )}

      <div className="relative max-w-md">
        <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
        <Input
          className="pl-9"
          placeholder="Search customer email, name, or company..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>

      {isLoading ? (
        <Skeleton className="h-64" />
      ) : customers.length === 0 ? (
        <EmptyState title="No customers found" description="Customers are automatically created when emails arrive." />
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-6 overflow-hidden">
            <div className="divide-y divide-slate-100 dark:divide-slate-800">
              {customers.map((c) => (
                <button
                  key={c.id}
                  onClick={() => {
                    setSelectedId(c.id);
                    setEditNotes(c.notes || '');
                  }}
                  className={`flex w-full items-center justify-between px-4 py-3 text-left transition hover:bg-slate-50 dark:hover:bg-slate-800/50 ${
                    selectedId === c.id ? 'bg-teal-50/60 dark:bg-teal-950/30' : ''
                  }`}
                >
                  <div>
                    <p className="text-sm font-semibold text-slate-900 dark:text-white">
                      {c.full_name || c.email}
                    </p>
                    <p className="text-xs text-slate-500">
                      {c.email} {c.company_name ? `• ${c.company_name}` : ''}
                    </p>
                  </div>
                  <span className="text-xs font-medium text-slate-500">{c.total_emails} emails</span>
                </button>
              ))}
            </div>
          </Card>

          <Card className="lg:col-span-6 p-5">
            {!detail ? (
              <p className="text-sm text-slate-500">Select a customer to view enquiries, quotations, and notes.</p>
            ) : (
              <div className="space-y-4">
                <div>
                  <h2 className="text-lg font-bold text-slate-900 dark:text-white">
                    {detail.full_name || 'Unnamed Contact'}
                  </h2>
                  <p className="text-xs text-slate-500">
                    {detail.email} {detail.company_name ? `• ${detail.company_name}` : ''}
                  </p>
                  {detail.phone && <p className="text-xs text-slate-500">Phone: {detail.phone}</p>}
                </div>

                <div>
                  <label className="text-xs font-medium text-slate-600 dark:text-slate-300">Account Notes</label>
                  <Textarea rows={3} className="mt-1" value={editNotes} onChange={(e) => setEditNotes(e.target.value)} />
                  <Button size="sm" variant="outline" className="mt-2" onClick={() => updateNotesMutation.mutate()}>
                    Save Notes
                  </Button>
                </div>

                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Recent Enquiries ({detail.emails.length})
                  </h3>
                  <ul className="mt-2 space-y-1.5 text-xs">
                    {detail.emails.slice(0, 6).map((e) => (
                      <li key={e.id} className="flex justify-between rounded-md bg-slate-50 p-2 dark:bg-slate-800/60">
                        <span className="truncate font-medium">{e.subject}</span>
                        <span className="text-slate-400 shrink-0 ml-2">{e.status}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                {user?.role !== 'employee' && customers.length > 1 && (
                  <div className="border-t border-slate-200 pt-3 dark:border-slate-800 space-y-2">
                    <p className="text-xs font-semibold text-slate-600 dark:text-slate-300 flex items-center gap-1">
                      <GitMerge className="h-3.5 w-3.5" /> Manual Merge Into Another Customer
                    </p>
                    <div className="flex gap-2">
                      <Select value={mergeTargetId} onChange={(e) => setMergeTargetId(e.target.value)}>
                        <option value="">Select target customer...</option>
                        {customers
                          .filter((c) => c.id !== detail.id)
                          .map((c) => (
                            <option key={c.id} value={c.id}>
                              {c.full_name || c.email} ({c.email})
                            </option>
                          ))}
                      </Select>
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={!mergeTargetId}
                        onClick={() => mergeMutation.mutate()}
                      >
                        Merge
                      </Button>
                    </div>
                  </div>
                )}
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
