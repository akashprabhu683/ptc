import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { Activity, Bot, Database, Mail, RefreshCw, Server } from 'lucide-react';
import { apiRequest } from '@/services/api';
import type { SystemHealth } from '@/types';
import { Badge, Button, Card, Skeleton } from '@/components/ui';

export function SystemHealthPage() {
  const { data: health, isLoading, refetch } = useQuery({
    queryKey: ['system-health'],
    queryFn: () => apiRequest<SystemHealth>('/health/system'),
  });

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">System Health & Monitoring</h1>
          <p className="text-sm text-slate-500">
            Live connectivity for PostgreSQL, Redis, Celery workers, OpenRouter AI, and connected mailboxes.
          </p>
        </div>
        <Button variant="outline" onClick={() => void refetch()}>
          <RefreshCw className="h-4 w-4" /> Refresh
        </Button>
      </div>

      {isLoading || !health ? (
        <Skeleton className="h-64" />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card className="p-4 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <Database className="h-5 w-5 text-teal-600" />
                <div>
                  <p className="text-xs text-slate-500">Database</p>
                  <p className="text-sm font-semibold">{health.database_status}</p>
                </div>
              </div>
              <Badge tone={health.database_status === 'healthy' ? 'green' : 'red'}>
                {health.database_status === 'healthy' ? 'OK' : 'Error'}
              </Badge>
            </Card>

            <Card className="p-4 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <Server className="h-5 w-5 text-blue-600" />
                <div>
                  <p className="text-xs text-slate-500">Redis & Worker</p>
                  <p className="text-sm font-semibold">{health.redis_status}</p>
                </div>
              </div>
              <Badge tone={health.redis_status === 'connected' ? 'green' : 'orange'}>
                {health.celery_worker_status}
              </Badge>
            </Card>

            <Card className="p-4 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <Bot className="h-5 w-5 text-teal-600" />
                <div>
                  <p className="text-xs text-slate-500">OpenRouter AI</p>
                  <p className="text-sm font-semibold">{health.ai_service_status}</p>
                </div>
              </div>
              <Badge tone={health.ai_service_status === 'configured' ? 'green' : 'orange'}>
                {health.ai_service_status === 'configured' ? 'Ready' : 'Setup Needed'}
              </Badge>
            </Card>

            <Card className="p-4 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <Activity className="h-5 w-5 text-slate-600" />
                <div>
                  <p className="text-xs text-slate-500">Supabase Auth/Storage</p>
                  <p className="text-sm font-semibold">
                    {health.supabase_configured ? 'Connected' : 'Local Mode'}
                  </p>
                </div>
              </div>
              <Badge tone={health.supabase_configured ? 'green' : 'neutral'}>
                {health.supabase_configured ? 'Active' : 'Dev'}
              </Badge>
            </Card>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Card className="p-4">
              <p className="text-xs text-slate-500">Last Successful Email Synchronization</p>
              <p className="mt-1 text-sm font-semibold">
                {health.last_successful_sync ? new Date(health.last_successful_sync).toLocaleString() : 'Never synced yet'}
              </p>
            </Card>
            <Card className="p-4">
              <p className="text-xs text-slate-500">Last Successful Automatic Acknowledgement</p>
              <p className="mt-1 text-sm font-semibold">
                {health.last_successful_acknowledgement
                  ? new Date(health.last_successful_acknowledgement).toLocaleString()
                  : 'None sent yet'}
              </p>
            </Card>
          </div>

          <Card className="p-5">
            <h2 className="mb-3 text-base font-semibold flex items-center gap-2">
              <Mail className="h-4 w-4 text-teal-600" /> Connected Mailboxes
            </h2>
            {health.email_accounts_summary.length === 0 ? (
              <p className="text-sm text-slate-500">No company mailboxes configured yet.</p>
            ) : (
              <div className="divide-y divide-slate-100 dark:divide-slate-800">
                {health.email_accounts_summary.map((acc) => (
                  <div key={acc.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm">
                    <div>
                      <p className="font-medium">{acc.email_address}</p>
                      <p className="text-xs text-slate-500">Provider: {acc.provider}</p>
                      {acc.last_error && <p className="text-xs text-red-600">{acc.last_error}</p>}
                    </div>
                    <Badge tone={acc.connection_status === 'connected' ? 'green' : acc.connection_status === 'error' ? 'red' : 'orange'}>
                      {acc.connection_status}
                    </Badge>
                  </div>
                ))}
              </div>
            )}
          </Card>

          <Card className="p-5">
            <h2 className="mb-3 text-base font-semibold text-red-700 dark:text-red-400">Recent Failure & Error Logs</h2>
            {health.recent_errors.length === 0 ? (
              <p className="text-sm text-slate-500">No errors logged.</p>
            ) : (
              <div className="space-y-2 text-xs">
                {health.recent_errors.map((e) => (
                  <div key={e.id} className="rounded-lg border border-red-200 bg-red-50/70 p-2.5 dark:border-red-900 dark:bg-red-950/30">
                    <div className="flex justify-between font-semibold text-red-800 dark:text-red-300">
                      <span>{e.event_type}</span>
                      <span>{new Date(e.created_at).toLocaleString()}</span>
                    </div>
                    <p className="mt-0.5 text-red-700 dark:text-red-200">{e.message}</p>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
