import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import {
  Archive,
  CheckSquare,
  Mail,
  MailOpen,
  Paperclip,
  RefreshCw,
  Search,
  Trash2,
} from 'lucide-react';
import { apiRequest } from '@/services/api';
import { useAuth } from '@/contexts/AuthContext';
import { useToast } from '@/contexts/ToastContext';
import type { CategoryItem, EmailListResponse } from '@/types';
import {
  AckBadge,
  Badge,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  Input,
  PriorityBadge,
  Select,
  Skeleton,
  cn,
} from '@/components/ui';

const FOLDERS = [
  { key: 'all', label: 'All Emails' },
  { key: 'unread', label: 'Unread' },
  { key: 'important', label: 'Important' },
  { key: 'urgent', label: 'Urgent' },
  { key: 'pending_replies', label: 'Pending Replies' },
  { key: 'assigned_to_me', label: 'Assigned to Me' },
  { key: 'sent', label: 'Sent' },
  { key: 'archived', label: 'Archived' },
  { key: 'spam', label: 'Spam' },
];

export function InboxPage() {
  const { user } = useAuth();
  const { pushToast } = useToast();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [folder, setFolder] = useState('all');
  const [productFilter, setProductFilter] = useState('');
  const [purposeFilter, setPurposeFilter] = useState('');
  const [priorityFilter, setPriorityFilter] = useState('');
  const [search, setSearch] = useState('');
  const [sortOrder, setSortOrder] = useState<'desc' | 'asc'>('desc');
  const [page, setPage] = useState(1);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);

  const { data: categories = [] } = useQuery({
    queryKey: ['categories'],
    queryFn: () => apiRequest<CategoryItem[]>('/categories'),
  });

  const params = new URLSearchParams({
    folder,
    page: String(page),
    page_size: '20',
    sort_order: sortOrder,
  });
  if (productFilter) params.set('product_category', productFilter);
  if (purposeFilter) params.set('email_purpose', purposeFilter);
  if (priorityFilter) params.set('priority', priorityFilter);
  if (search.trim()) params.set('search', search.trim());

  const { data, isLoading, refetch } = useQuery({
    queryKey: ['emails', folder, productFilter, purposeFilter, priorityFilter, search, sortOrder, page],
    queryFn: () => apiRequest<EmailListResponse>(`/emails?${params.toString()}`),
    refetchInterval: 4000,
  });

  const bulkMutation = useMutation({
    mutationFn: (action: 'mark_read' | 'mark_unread' | 'archive' | 'delete') =>
      apiRequest('/emails/bulk', {
        method: 'POST',
        body: JSON.stringify({ email_ids: selectedIds, action }),
      }),
    onSuccess: (_res, action) => {
      pushToast('success', `Bulk action '${action}' applied`);
      setSelectedIds([]);
      setConfirmDeleteOpen(false);
      void queryClient.invalidateQueries({ queryKey: ['emails'] });
    },
    onError: (err) => {
      pushToast('error', 'Bulk action failed', err instanceof Error ? err.message : undefined);
    },
  });

  const productCategories = categories.filter((c) => c.category_type === 'product');
  const purposeCategories = categories.filter((c) => c.category_type === 'purpose');

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const toggleAll = () => {
    const items = data?.items || [];
    if (selectedIds.length === items.length && items.length > 0) {
      setSelectedIds([]);
    } else {
      setSelectedIds(items.map((i) => i.id));
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Email Inbox</h1>
          <p className="text-sm text-slate-500">Categorized customer enquiries, AI insights, and response tracking</p>
        </div>
        <Button variant="outline" onClick={() => void refetch()}>
          <RefreshCw className="h-4 w-4" />
          Refresh
        </Button>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* Left Filters Sidebar */}
        <Card className="p-3 lg:col-span-3 space-y-5 h-fit">
          <div>
            <p className="px-2 pb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">Folders</p>
            <div className="space-y-0.5">
              {FOLDERS.map((f) => (
                <button
                  key={f.key}
                  onClick={() => {
                    setFolder(f.key);
                    setPage(1);
                  }}
                  className={cn(
                    'flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-sm font-medium transition-colors',
                    folder === f.key
                      ? 'bg-[#1E3A5F] text-white dark:bg-teal-600'
                      : 'text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800'
                  )}
                >
                  <span>{f.label}</span>
                </button>
              ))}
            </div>
          </div>

          <div>
            <p className="px-2 pb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Product Category
            </p>
            <Select
              value={productFilter}
              onChange={(e) => {
                setProductFilter(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All Products</option>
              {productCategories.map((c) => (
                <option key={c.id} value={c.name}>
                  {c.name}
                </option>
              ))}
            </Select>
          </div>

          <div>
            <p className="px-2 pb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Email Purpose
            </p>
            <Select
              value={purposeFilter}
              onChange={(e) => {
                setPurposeFilter(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All Purposes</option>
              {purposeCategories.map((c) => (
                <option key={c.id} value={c.name}>
                  {c.name}
                </option>
              ))}
            </Select>
          </div>

          <div>
            <p className="px-2 pb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">Priority</p>
            <Select
              value={priorityFilter}
              onChange={(e) => {
                setPriorityFilter(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All Priorities</option>
              <option value="Urgent">Urgent</option>
              <option value="High">High</option>
              <option value="Normal">Normal</option>
              <option value="Low">Low</option>
            </Select>
          </div>
        </Card>

        {/* Right Email List */}
        <div className="lg:col-span-9 space-y-3">
          <Card className="p-3 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <Input
                className="pl-9"
                placeholder="Search sender, subject, or message content..."
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
              />
            </div>
            <div className="flex items-center gap-2">
              <Select className="w-40" value={sortOrder} onChange={(e) => setSortOrder(e.target.value as 'asc' | 'desc')}>
                <option value="desc">Newest first</option>
                <option value="asc">Oldest first</option>
              </Select>
            </div>
          </Card>

          {selectedIds.length > 0 && (
            <Card className="p-2.5 flex flex-wrap items-center justify-between gap-2 bg-slate-100/80 dark:bg-slate-800/70">
              <span className="text-xs font-medium text-slate-700 dark:text-slate-200">
                {selectedIds.length} selected
              </span>
              <div className="flex flex-wrap gap-2">
                <Button size="sm" variant="outline" onClick={() => bulkMutation.mutate('mark_read')}>
                  <MailOpen className="h-3.5 w-3.5" /> Mark Read
                </Button>
                <Button size="sm" variant="outline" onClick={() => bulkMutation.mutate('mark_unread')}>
                  <Mail className="h-3.5 w-3.5" /> Mark Unread
                </Button>
                <Button size="sm" variant="outline" onClick={() => bulkMutation.mutate('archive')}>
                  <Archive className="h-3.5 w-3.5" /> Archive
                </Button>
                {user?.role !== 'employee' && (
                  <Button size="sm" variant="danger" onClick={() => setConfirmDeleteOpen(true)}>
                    <Trash2 className="h-3.5 w-3.5" /> Delete
                  </Button>
                )}
              </div>
            </Card>
          )}

          <Card className="overflow-hidden">
            <div className="flex items-center justify-between border-b border-slate-200 px-4 py-2.5 text-xs text-slate-500 dark:border-slate-800">
              <button onClick={toggleAll} className="inline-flex items-center gap-2 font-medium hover:text-slate-900">
                <CheckSquare className="h-4 w-4" />
                Select page
              </button>
              <span>{data?.total ?? 0} total messages</span>
            </div>

            {isLoading ? (
              <div className="space-y-2 p-4">
                {Array.from({ length: 6 }).map((_, idx) => (
                  <Skeleton key={idx} className="h-16" />
                ))}
              </div>
            ) : (data?.items || []).length === 0 ? (
              <div className="p-6">
                <EmptyState
                  title="No matching emails found"
                  description="Adjust your folder or category filters, or sync your connected IMAP mailbox."
                />
              </div>
            ) : (
              <div className="divide-y divide-slate-100 dark:divide-slate-800">
                {data!.items.map((item) => (
                  <div
                    key={item.id}
                    className={cn(
                      'flex items-start gap-3 px-4 py-3.5 transition-colors hover:bg-slate-50 dark:hover:bg-slate-800/50',
                      !item.is_read && 'bg-blue-50/40 dark:bg-blue-950/20'
                    )}
                  >
                    <input
                      type="checkbox"
                      checked={selectedIds.includes(item.id)}
                      onChange={() => toggleSelect(item.id)}
                      className="mt-1.5 h-4 w-4 rounded border-slate-300 text-teal-600 focus:ring-teal-500"
                    />
                    <button
                      onClick={() => navigate(`/inbox/${item.id}`)}
                      className="flex-1 min-w-0 text-left"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2 min-w-0">
                          <span
                            className={cn(
                              'truncate text-sm',
                              !item.is_read
                                ? 'font-semibold text-slate-900 dark:text-white'
                                : 'font-medium text-slate-700 dark:text-slate-300'
                            )}
                          >
                            {item.sender_name || item.sender_email}
                          </span>
                          <span className="hidden sm:inline text-xs text-slate-400 truncate">&lt;{item.sender_email}&gt;</span>
                        </div>
                        <span className="text-xs text-slate-400 shrink-0">
                          {new Date(item.received_at).toLocaleString()}
                        </span>
                      </div>

                      <p
                        className={cn(
                          'mt-0.5 truncate text-sm',
                          !item.is_read ? 'font-semibold text-slate-900 dark:text-slate-100' : 'text-slate-800 dark:text-slate-200'
                        )}
                      >
                        {item.subject}
                      </p>
                      <p className="mt-0.5 truncate text-xs text-slate-500 dark:text-slate-400">{item.snippet}</p>

                      <div className="mt-2 flex flex-wrap items-center gap-1.5">
                        {item.product_category && <Badge tone="teal">{item.product_category}</Badge>}
                        {item.email_purpose && <Badge tone="blue">{item.email_purpose}</Badge>}
                        <PriorityBadge priority={item.priority} />
                        <AckBadge status={item.ack_status} />
                        {item.assigned_employee_name && <Badge tone="neutral">Assigned: {item.assigned_employee_name}</Badge>}
                        {item.attachment_count > 0 && (
                          <span className="inline-flex items-center gap-1 text-xs text-slate-500">
                            <Paperclip className="h-3 w-3" /> {item.attachment_count}
                          </span>
                        )}
                      </div>
                    </button>
                  </div>
                ))}
              </div>
            )}

            {data && data.total_pages > 1 && (
              <div className="flex items-center justify-between border-t border-slate-200 px-4 py-3 dark:border-slate-800">
                <Button size="sm" variant="outline" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
                  Previous
                </Button>
                <span className="text-xs text-slate-500">
                  Page {data.page} of {data.total_pages}
                </span>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={page >= data.total_pages}
                  onClick={() => setPage((p) => p + 1)}
                >
                  Next
                </Button>
              </div>
            )}
          </Card>
        </div>
      </div>

      <ConfirmDialog
        open={confirmDeleteOpen}
        danger
        title="Delete selected emails?"
        description="Selected emails will be soft-deleted from the active inbox."
        confirmLabel="Delete Emails"
        onCancel={() => setConfirmDeleteOpen(false)}
        onConfirm={() => bulkMutation.mutate('delete')}
      />
    </div>
  );
}
