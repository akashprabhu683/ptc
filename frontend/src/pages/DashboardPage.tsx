import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import {
  AlertOctagon,
  Bot,
  CheckCircle2,
  Clock,
  Inbox,
  MailCheck,
  MailOpen,
  Send,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiRequest } from '@/services/api';
import { useAuth } from '@/contexts/AuthContext';
import type { AnalyticsOverview, EmailAccount } from '@/types';
import { Badge, Card, EmptyState, Skeleton } from '@/components/ui';

const CHART_COLORS = ['#1E3A5F', '#0D9488', '#2563EB', '#D97706', '#475569', '#DC2626', '#4F46E5'];

export function DashboardPage() {
  const { user } = useAuth();
  const [granularity, setGranularity] = useState<'day' | 'week' | 'month'>('day');

  const { data: emailAccounts = [] } = useQuery({
    queryKey: ['email-accounts'],
    queryFn: () => apiRequest<EmailAccount[]>('/email-accounts'),
    enabled: Boolean(user && ['owner', 'admin', 'manager'].includes(user.role)),
  });

  const { data: overview, isLoading: loadingOverview } = useQuery({
    queryKey: ['analytics', 'overview'],
    queryFn: () => apiRequest<AnalyticsOverview>('/analytics/overview'),
    refetchInterval: 5000,
  });

  const { data: volume = [] } = useQuery({
    queryKey: ['analytics', 'volume', granularity],
    queryFn: () =>
      apiRequest<Array<{ period: string; incoming: number; outgoing: number }>>(
        `/analytics/email-volume?granularity=${granularity}`
      ),
  });

  const { data: productDemand = [] } = useQuery({
    queryKey: ['analytics', 'product-demand'],
    queryFn: () => apiRequest<Array<{ category: string; count: number }>>('/analytics/product-demand'),
  });

  const { data: purposeData = [] } = useQuery({
    queryKey: ['analytics', 'email-purpose'],
    queryFn: () => apiRequest<Array<{ category: string; count: number }>>('/analytics/email-purpose'),
  });

  const { data: performance } = useQuery({
    queryKey: ['analytics', 'performance'],
    queryFn: () =>
      apiRequest<{
        avg_response_minutes: number | null;
        pending_enquiries: number;
        resolved_enquiries: number;
        employees: Array<{
          employee_id: string;
          employee_name: string;
          assigned_count: number;
          pending_count: number;
          resolved_count: number;
          avg_response_minutes: number | null;
        }>;
      }>('/analytics/response-performance'),
  });

  const kpis = [
    { label: 'Total Emails', value: overview?.total_emails ?? 0, icon: Inbox, tone: 'text-slate-700 bg-slate-100' },
    { label: 'New Emails', value: overview?.new_emails ?? 0, icon: MailOpen, tone: 'text-blue-700 bg-blue-50' },
    { label: 'Unread Emails', value: overview?.unread_emails ?? 0, icon: MailCheck, tone: 'text-amber-700 bg-amber-50' },
    { label: 'AI Classified', value: overview?.ai_classified_emails ?? 0, icon: Bot, tone: 'text-teal-700 bg-teal-50' },
    { label: 'Pending Replies', value: overview?.pending_replies ?? 0, icon: Clock, tone: 'text-orange-700 bg-orange-50' },
    { label: 'Acks Sent', value: overview?.acknowledgements_sent ?? 0, icon: Send, tone: 'text-emerald-700 bg-emerald-50' },
    { label: 'Urgent Emails', value: overview?.urgent_emails ?? 0, icon: AlertOctagon, tone: 'text-red-700 bg-red-50' },
    { label: 'Resolved Enquiries', value: overview?.resolved_enquiries ?? 0, icon: CheckCircle2, tone: 'text-emerald-700 bg-emerald-50' },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">Operations Dashboard</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Live database telemetry across connected mailboxes, AI classification, and customer response SLAs.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Link
            to="/inbox"
            className="rounded-lg bg-[#1E3A5F] px-3.5 py-2 text-sm font-medium text-white hover:bg-[#172A46]"
          >
            Open Email Inbox
          </Link>
        </div>
      </div>

      {/* Onboarding prompt for newly created companies without a connected mailbox */}
      {user && ['owner', 'admin'].includes(user.role) && emailAccounts.length === 0 && (
        <Card className="border-teal-200 bg-teal-50/70 p-4 dark:border-teal-900 dark:bg-teal-950/30">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h2 className="text-sm font-semibold text-teal-900 dark:text-teal-200">
                Connect Your Company Mailbox to Start Receiving & Auto-Classifying Emails
              </h2>
              <p className="text-xs text-teal-700 dark:text-teal-300 mt-0.5">
                Link any Gmail, Microsoft 365, Zoho, or custom domain IMAP/SMTP account to enable automatic sync, AI classification, and customer acknowledgements.
              </p>
            </div>
            <Link
              to="/settings"
              className="shrink-0 rounded-lg bg-teal-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-teal-700"
            >
              Connect IMAP / SMTP →
            </Link>
          </div>
        </Card>
      )}

      {/* KPI Grid */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {loadingOverview
          ? Array.from({ length: 8 }).map((_, idx) => <Skeleton key={idx} className="h-24" />)
          : kpis.map((kpi) => (
              <Card key={kpi.label} className="p-4">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-slate-500 dark:text-slate-400">{kpi.label}</span>
                  <div className={`rounded-lg p-2 ${kpi.tone}`}>
                    <kpi.icon className="h-4 w-4" />
                  </div>
                </div>
                <p className="mt-2 text-2xl font-bold text-slate-900 dark:text-white">{kpi.value}</p>
              </Card>
            ))}
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card className="p-5 lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-slate-900 dark:text-white">Email Volume</h2>
              <p className="text-xs text-slate-500">Incoming vs outgoing correspondence</p>
            </div>
            <div className="flex rounded-lg border border-slate-200 p-0.5 dark:border-slate-700">
              {(['day', 'week', 'month'] as const).map((g) => (
                <button
                  key={g}
                  onClick={() => setGranularity(g)}
                  className={`rounded-md px-2.5 py-1 text-xs font-medium capitalize ${
                    granularity === g ? 'bg-[#1E3A5F] text-white' : 'text-slate-600 dark:text-slate-400'
                  }`}
                >
                  {g}
                </button>
              ))}
            </div>
          </div>
          {volume.length === 0 ? (
            <EmptyState
              title="No email volume data yet"
              description="Connect a mailbox in Settings -> Email Integration to start receiving customer emails."
            />
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={volume}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="period" tick={{ fontSize: 12 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Legend />
                  <Line type="monotone" dataKey="incoming" name="Incoming" stroke="#1E3A5F" strokeWidth={2} />
                  <Line type="monotone" dataKey="outgoing" name="Outgoing" stroke="#0D9488" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        <Card className="p-5">
          <h2 className="text-base font-semibold text-slate-900 dark:text-white">Email Purpose Breakdown</h2>
          <p className="mb-4 text-xs text-slate-500">Enquiries, quotations, orders & support</p>
          {purposeData.length === 0 ? (
            <EmptyState title="No classified emails yet" description="Purposes appear once emails are ingested." />
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={purposeData} dataKey="count" nameKey="category" innerRadius={48} outerRadius={80} paddingAngle={2}>
                    {purposeData.map((_, idx) => (
                      <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>
      </div>

      {/* Product Demand + Response Performance */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card className="p-5">
          <h2 className="text-base font-semibold text-slate-900 dark:text-white">Product Category Demand</h2>
          <p className="mb-4 text-xs text-slate-500">Customer enquiries grouped by industrial product line</p>
          {productDemand.length === 0 ? (
            <EmptyState title="No product demand recorded" description="Incoming product enquiries will populate here." />
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={productDemand.slice(0, 8)} layout="vertical" margin={{ left: 24 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis type="number" allowDecimals={false} tick={{ fontSize: 12 }} />
                  <YAxis dataKey="category" type="category" width={125} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" name="Enquiries" fill="#0D9488" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        <Card className="p-5">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-slate-900 dark:text-white">Response Performance</h2>
              <p className="text-xs text-slate-500">Team workload and average first-response time</p>
            </div>
            <Badge tone="teal">
              Avg: {performance?.avg_response_minutes != null ? `${performance.avg_response_minutes} min` : 'N/A'}
            </Badge>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs text-slate-500 dark:border-slate-800">
                  <th className="py-2 font-medium">Employee</th>
                  <th className="py-2 font-medium">Assigned</th>
                  <th className="py-2 font-medium">Pending</th>
                  <th className="py-2 font-medium">Resolved</th>
                  <th className="py-2 font-medium">Avg Response</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {(performance?.employees || []).map((emp) => (
                  <tr key={emp.employee_id}>
                    <td className="py-2.5 font-medium text-slate-900 dark:text-slate-100">{emp.employee_name}</td>
                    <td className="py-2.5">{emp.assigned_count}</td>
                    <td className="py-2.5">
                      <Badge tone={emp.pending_count > 0 ? 'orange' : 'neutral'}>{emp.pending_count}</Badge>
                    </td>
                    <td className="py-2.5 text-emerald-700 font-medium">{emp.resolved_count}</td>
                    <td className="py-2.5 text-slate-500">
                      {emp.avg_response_minutes != null ? `${emp.avg_response_minutes} min` : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>

      {/* Recent Activity */}
      <Card className="p-5">
        <h2 className="mb-3 text-base font-semibold text-slate-900 dark:text-white">Recent System Activity</h2>
        {(overview?.recent_activity || []).length === 0 ? (
          <p className="text-sm text-slate-500">No recent activity logged yet.</p>
        ) : (
          <div className="divide-y divide-slate-100 dark:divide-slate-800">
            {overview!.recent_activity.map((item) => (
              <div key={item.id} className="flex items-center justify-between py-2.5 text-sm">
                <div className="flex items-center gap-2.5 min-w-0">
                  <Badge tone={item.level === 'error' ? 'red' : item.level === 'warning' ? 'orange' : 'teal'}>
                    {item.event_type}
                  </Badge>
                  <span className="truncate text-slate-700 dark:text-slate-300">{item.message}</span>
                </div>
                <span className="ml-4 shrink-0 text-xs text-slate-400">
                  {new Date(item.created_at).toLocaleString()}
                </span>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
