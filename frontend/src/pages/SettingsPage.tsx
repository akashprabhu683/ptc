import React, { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Bot,
  Building2,
  Eye,
  Mail,
  Plus,
  RefreshCw,
  Shield,
  Sliders,
  Tag,
  Trash2,
  Zap,
} from 'lucide-react';
import { apiRequest } from '@/services/api';
import { useAuth } from '@/contexts/AuthContext';
import { useToast } from '@/contexts/ToastContext';
import type {
  AutomationRuleItem,
  CategoryItem,
  CompanySettings,
  EmailAccount,
  EmailTemplateItem,
} from '@/types';
import { Badge, Button, Card, Input, Select, Skeleton, Textarea } from '@/components/ui';

type SettingsTab = 'company' | 'email' | 'ai' | 'categories' | 'automation' | 'templates' | 'security';

export function SettingsPage() {
  const { user } = useAuth();
  const { pushToast } = useToast();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<SettingsTab>('email');

  const isAdmin = user?.role === 'owner' || user?.role === 'admin';

  // --- Queries ---
  const { data: settings, isLoading: loadingSettings } = useQuery({
    queryKey: ['settings', 'company'],
    queryFn: () => apiRequest<CompanySettings>('/settings/company'),
  });

  const { data: accounts = [] } = useQuery({
    queryKey: ['email-accounts'],
    queryFn: () => apiRequest<EmailAccount[]>('/email-accounts'),
    refetchInterval: 5000,
  });

  const { data: categories = [] } = useQuery({
    queryKey: ['categories', 'all'],
    queryFn: () => apiRequest<CategoryItem[]>('/categories?include_inactive=true'),
  });

  const { data: templates = [] } = useQuery({
    queryKey: ['templates'],
    queryFn: () => apiRequest<EmailTemplateItem[]>('/templates'),
  });

  const { data: rules = [] } = useQuery({
    queryKey: ['automation-rules'],
    queryFn: () => apiRequest<AutomationRuleItem[]>('/automation/rules'),
  });

  const { data: catalog = [] } = useQuery({
    queryKey: ['catalog'],
    queryFn: () =>
      apiRequest<
        Array<{
          id: string;
          sku: string;
          name: string;
          category: string;
          unit: string;
          verified_unit_price: number | null;
          currency: string;
        }>
      >('/settings/catalog'),
  });

  const { data: auditLogs = [] } = useQuery({
    queryKey: ['activity-logs'],
    queryFn: () =>
      apiRequest<Array<{ id: string; event_type: string; level: string; message: string; created_at: string }>>(
        '/settings/activity-logs?limit=50'
      ),
    enabled: tab === 'security',
  });

  // --- Company Form State ---
  const [companyName, setCompanyName] = useState('');
  const [companyWebsite, setCompanyWebsite] = useState('');
  const [companyEmail, setCompanyEmail] = useState('');
  const [companyPhone, setCompanyPhone] = useState('');
  const [companyAddress, setCompanyAddress] = useState('');
  const [companySignature, setCompanySignature] = useState('');

  // --- AI Form State ---
  const [openrouterKey, setOpenrouterKey] = useState('');
  const [aiModel, setAiModel] = useState('openai/gpt-4o-mini');
  const [aiTemp, setAiTemp] = useState('0.1');
  const [aiMaxTokens, setAiMaxTokens] = useState('1200');
  const [aiThreshold, setAiThreshold] = useState('0.7');
  const [aiClassifyEnabled, setAiClassifyEnabled] = useState(true);
  const [aiReplyEnabled, setAiReplyEnabled] = useState(true);

  // --- Automation Toggles ---
  const [autoAckEnabled, setAutoAckEnabled] = useState(true);
  const [spamProtection, setSpamProtection] = useState(true);
  const [dupProtection, setDupProtection] = useState(true);
  const [humanApproval, setHumanApproval] = useState(true);
  const [ackDisplayName, setAckDisplayName] = useState('PTC Trade System');

  useEffect(() => {
    const params = new URLSearchParams(window.location.hash.slice(1));
    const oauthStatus = params.get('gmail_oauth');
    if (!oauthStatus) return;

    const cleanUrl = () => window.history.replaceState(null, '', window.location.pathname + window.location.search);
    if (oauthStatus !== 'complete') {
      cleanUrl();
      sessionStorage.removeItem('gmail_oauth_nonce');
      pushToast('error', 'Google authorization not completed', 'You can retry connecting Gmail sending.');
      return;
    }

    const code = params.get('code') || '';
    const state = params.get('state') || '';
    const nonce = params.get('nonce') || '';
    const expectedNonce = sessionStorage.getItem('gmail_oauth_nonce');
    cleanUrl();
    if (!code || !state || !nonce || !expectedNonce || nonce !== expectedNonce) {
      sessionStorage.removeItem('gmail_oauth_nonce');
      pushToast('error', 'Google authorization rejected', 'The authorization did not originate from this browser session. Start again from Settings.');
      return;
    }

    void apiRequest<{ status: string }>('/email-accounts/oauth/google/complete', {
      method: 'POST',
      body: JSON.stringify({ code, state, nonce }),
    }).then(() => {
      sessionStorage.removeItem('gmail_oauth_nonce');
      pushToast('success', 'Gmail sending connected');
      void queryClient.invalidateQueries({ queryKey: ['email-accounts'] });
    }).catch((error) => {
      sessionStorage.removeItem('gmail_oauth_nonce');
      const message = error instanceof Error ? error.message : 'Google authorization could not be completed';
      pushToast('error', 'Gmail authorization failed', message);
    });
  }, [pushToast, queryClient]);

  useEffect(() => {
    if (settings) {
      setCompanyName(settings.name);
      setCompanyWebsite(settings.website || '');
      setCompanyEmail(settings.contact_email || '');
      setCompanyPhone(settings.contact_phone || '');
      setCompanyAddress(settings.address || '');
      setCompanySignature(settings.default_signature || '');

      setAiModel(settings.ai_model);
      setAiTemp(String(settings.ai_temperature));
      setAiMaxTokens(String(settings.ai_max_tokens));
      setAiThreshold(String(settings.ai_confidence_threshold));
      setAiClassifyEnabled(settings.ai_classification_enabled);
      setAiReplyEnabled(settings.ai_reply_enabled);

      setAutoAckEnabled(settings.auto_acknowledgement_enabled);
      setSpamProtection(settings.spam_protection_enabled);
      setDupProtection(settings.duplicate_protection_enabled);
      setHumanApproval(settings.human_approval_required);
      setAckDisplayName(settings.ack_sender_display_name);
      setSenderName((prev) => prev || settings.name);
    }
  }, [settings]);

  // --- Email Integration Form State ---
  const [provider, setProvider] = useState<'gmail' | 'microsoft_365' | 'custom_imap'>('gmail');
  const [presetHint, setPresetHint] = useState<'gmail' | 'microsoft_365' | 'zoho' | 'yahoo' | 'custom_imap'>('gmail');
  const [accountName, setAccountName] = useState('Official Company Mailbox');
  const [emailAddress, setEmailAddress] = useState('');
  const [senderName, setSenderName] = useState('');
  const [imapHost, setImapHost] = useState('imap.gmail.com');
  const [imapPort, setImapPort] = useState('993');
  const [imapSecurity, setImapSecurity] = useState<'ssl_tls' | 'starttls' | 'none'>('ssl_tls');
  const [imapUsername, setImapUsername] = useState('');
  const [imapPassword, setImapPassword] = useState('');
  const [imapFolder, setImapFolder] = useState('INBOX');
  const [sameSmtpCreds, setSameSmtpCreds] = useState(true);
  const [smtpHost, setSmtpHost] = useState('smtp.gmail.com');
  const [smtpPort, setSmtpPort] = useState('465');
  const [smtpSecurity, setSmtpSecurity] = useState<'ssl_tls' | 'starttls' | 'none'>('ssl_tls');
  const [smtpAuthMethod, setSmtpAuthMethod] = useState<'password' | 'oauth2'>('password');
  const [smtpUsername, setSmtpUsername] = useState('');
  const [smtpPassword, setSmtpPassword] = useState('');
  const [oauthToken, setOauthToken] = useState('');
  const [pollingInterval, setPollingInterval] = useState('15');
  const [testBeforeSave, setTestBeforeSave] = useState(true);
  const [testResult, setTestResult] = useState<{
    imap_ok: boolean;
    smtp_ok: boolean;
    imap_message: string;
    smtp_message: string;
  } | null>(null);
  const [connectError, setConnectError] = useState<string | null>(null);

  const applyProviderPreset = (p: 'gmail' | 'microsoft_365' | 'zoho' | 'yahoo' | 'custom_imap') => {
    setPresetHint(p);
    if (p === 'gmail') {
      setProvider('gmail');
      setImapHost('imap.gmail.com');
      setImapPort('993');
      setImapSecurity('ssl_tls');
      setSmtpHost('smtp.gmail.com');
      setSmtpPort('465');
      setSmtpSecurity('ssl_tls');
      setSmtpAuthMethod('password');
    } else if (p === 'microsoft_365') {
      setProvider('microsoft_365');
      setImapHost('outlook.office365.com');
      setImapPort('993');
      setImapSecurity('ssl_tls');
      setSmtpHost('smtp.office365.com');
      setSmtpPort('587');
      setSmtpSecurity('starttls');
      setSmtpAuthMethod('oauth2');
    } else if (p === 'zoho') {
      setProvider('custom_imap');
      setImapHost('imap.zoho.com');
      setImapPort('993');
      setImapSecurity('ssl_tls');
      setSmtpHost('smtp.zoho.com');
      setSmtpPort('465');
      setSmtpSecurity('ssl_tls');
      setSmtpAuthMethod('password');
    } else if (p === 'yahoo') {
      setProvider('custom_imap');
      setImapHost('imap.mail.yahoo.com');
      setImapPort('993');
      setImapSecurity('ssl_tls');
      setSmtpHost('smtp.mail.yahoo.com');
      setSmtpPort('465');
      setSmtpSecurity('ssl_tls');
      setSmtpAuthMethod('password');
    } else {
      setProvider('custom_imap');
      setImapHost('');
      setImapPort('993');
      setImapSecurity('ssl_tls');
      setSmtpHost('');
      setSmtpPort('587');
      setSmtpSecurity('starttls');
      setSmtpAuthMethod('password');
    }
  };

  // --- Category & Template & Catalog local states ---
  const [newCatName, setNewCatName] = useState('');
  const [newCatType, setNewCatType] = useState<'product' | 'purpose'>('product');
  const [previewData, setPreviewData] = useState<{ subject: string; body: string } | null>(null);
  const [editingTemplate, setEditingTemplate] = useState<EmailTemplateItem | null>(null);
  const [tplSubject, setTplSubject] = useState('');
  const [tplBody, setTplBody] = useState('');

  const [catSku, setCatSku] = useState('');
  const [catName, setCatName] = useState('');
  const [catCategory, setCatCategory] = useState('Copper Wires');
  const [catPrice, setCatPrice] = useState('');

  // --- Mutations ---
  const saveCompanyMutation = useMutation({
    mutationFn: () =>
      apiRequest('/settings/company', {
        method: 'PATCH',
        body: JSON.stringify({
          name: companyName,
          website: companyWebsite || null,
          contact_email: companyEmail || null,
          contact_phone: companyPhone || null,
          address: companyAddress || null,
          default_signature: companySignature || null,
        }),
      }),
    onSuccess: () => {
      pushToast('success', 'Company settings saved');
      void queryClient.invalidateQueries({ queryKey: ['settings'] });
    },
    onError: (err) => pushToast('error', 'Save failed', err instanceof Error ? err.message : undefined),
  });

  const saveAiMutation = useMutation({
    mutationFn: () =>
      apiRequest('/settings/ai', {
        method: 'PATCH',
        body: JSON.stringify({
          ...(openrouterKey.trim() ? { openrouter_api_key: openrouterKey.trim() } : {}),
          ai_model: aiModel,
          ai_temperature: Number(aiTemp),
          ai_max_tokens: Number(aiMaxTokens),
          ai_confidence_threshold: Number(aiThreshold),
          ai_classification_enabled: aiClassifyEnabled,
          ai_reply_enabled: aiReplyEnabled,
        }),
      }),
    onSuccess: () => {
      setOpenrouterKey('');
      pushToast('success', 'AI configuration saved');
      void queryClient.invalidateQueries({ queryKey: ['settings'] });
    },
    onError: (err) => pushToast('error', 'AI settings save failed', err instanceof Error ? err.message : undefined),
  });

  const saveAutomationMutation = useMutation({
    mutationFn: () =>
      apiRequest('/settings/automation', {
        method: 'PATCH',
        body: JSON.stringify({
          auto_acknowledgement_enabled: autoAckEnabled,
          spam_protection_enabled: spamProtection,
          duplicate_protection_enabled: dupProtection,
          human_approval_required: humanApproval,
          ack_sender_display_name: ackDisplayName,
        }),
      }),
    onSuccess: () => {
      pushToast('success', 'Automation settings saved');
      void queryClient.invalidateQueries({ queryKey: ['settings'] });
    },
  });

  const buildEmailPayload = () => {
    const cleanEmail = emailAddress.trim();
    const cleanImapUser = (imapUsername || cleanEmail).trim();
    const cleanSmtpUser = sameSmtpCreds ? cleanImapUser : (smtpUsername || cleanImapUser || cleanEmail).trim();
    const effectiveImapPw = imapPassword || smtpPassword || null;
    const effectiveSmtpPw = sameSmtpCreds ? effectiveImapPw : (smtpPassword || imapPassword || null);
    return {
      provider,
      account_name: accountName.trim() || 'Official Company Mailbox',
      email_address: cleanEmail,
      sender_name: senderName.trim() || settings?.name || 'Sales Team',
      sender_email: cleanEmail,
      imap_host: imapHost.trim(),
      imap_port: Number(imapPort),
      imap_security: imapSecurity,
      imap_username: cleanImapUser,
      imap_password: effectiveImapPw,
      imap_folder: imapFolder.trim() || 'INBOX',
      smtp_host: smtpHost.trim(),
      smtp_port: Number(smtpPort),
      smtp_security: smtpSecurity,
      smtp_auth_method: smtpAuthMethod,
      smtp_username: cleanSmtpUser,
      smtp_password: effectiveSmtpPw,
      oauth_access_token: oauthToken.trim() || null,
      polling_interval_seconds: Number(pollingInterval) || 15,
      test_before_save: testBeforeSave,
    };
  };

  const testConnectionMutation = useMutation({
    mutationFn: () => {
      setConnectError(null);
      return apiRequest<{ imap_ok: boolean; smtp_ok: boolean; imap_message: string; smtp_message: string }>(
        '/email-accounts/test',
        {
          method: 'POST',
          body: JSON.stringify(buildEmailPayload()),
        }
      );
    },
    onSuccess: (res) => {
      setTestResult(res);
      if (res.imap_ok && res.smtp_ok) {
        pushToast('success', 'IMAP & SMTP connection verified');
      } else {
        pushToast('error', 'Connection check reported errors');
      }
    },
    onError: (err) => {
      const msg = err instanceof Error ? err.message : 'Connection test failed';
      setConnectError(msg);
      pushToast('error', 'Connection test failed', msg);
    },
  });

  const connectGoogleSending = async (accountId: string) => {
    const nonce = window.crypto.randomUUID();
    sessionStorage.setItem('gmail_oauth_nonce', nonce);
    try {
      const result = await apiRequest<{ authorization_url: string }>(`/email-accounts/${accountId}/oauth/google/start`, {
        method: 'POST',
        body: JSON.stringify({ nonce }),
      });
      window.location.assign(result.authorization_url);
    } catch (error) {
      sessionStorage.removeItem('gmail_oauth_nonce');
      const message = error instanceof Error ? error.message : 'Could not start Google authorization';
      pushToast('error', 'Google authorization unavailable', message);
    }
  };

  const connectMailboxMutation = useMutation({
    mutationFn: () => {
      setConnectError(null);
      return apiRequest('/email-accounts/connect', {
        method: 'POST',
        body: JSON.stringify(buildEmailPayload()),
      });
    },
    onSuccess: () => {
      pushToast('success', 'Mailbox connected & encrypted credentials stored');
      setConnectError(null);
      setImapPassword('');
      setSmtpPassword('');
      setOauthToken('');
      void queryClient.invalidateQueries({ queryKey: ['email-accounts'] });
    },
    onError: (err) => {
      const msg = err instanceof Error ? err.message : 'Could not connect mailbox';
      setConnectError(msg);
      pushToast('error', 'Could not connect mailbox', msg);
    },
  });

  const syncNowMutation = useMutation({
    mutationFn: (accId: string) =>
      apiRequest<{ fetched: number; newly_ingested: number }>(`/email-accounts/${accId}/sync`, { method: 'POST' }),
    onSuccess: (res) => {
      pushToast('success', `Sync complete`, `Fetched ${res.fetched}, newly ingested ${res.newly_ingested}`);
      void queryClient.invalidateQueries({ queryKey: ['email-accounts'] });
      void queryClient.invalidateQueries({ queryKey: ['emails'] });
    },
    onError: (err) => pushToast('error', 'IMAP sync failed', err instanceof Error ? err.message : undefined),
  });

  const deleteAccountMutation = useMutation({
    mutationFn: (accId: string) => apiRequest(`/email-accounts/${accId}`, { method: 'DELETE' }),
    onSuccess: () => {
      pushToast('success', 'Email account removed');
      void queryClient.invalidateQueries({ queryKey: ['email-accounts'] });
    },
  });

  const createCategoryMutation = useMutation({
    mutationFn: () =>
      apiRequest('/categories', {
        method: 'POST',
        body: JSON.stringify({ name: newCatName, category_type: newCatType }),
      }),
    onSuccess: () => {
      setNewCatName('');
      pushToast('success', 'Category created');
      void queryClient.invalidateQueries({ queryKey: ['categories'] });
    },
    onError: (err) => pushToast('error', 'Failed', err instanceof Error ? err.message : undefined),
  });

  const toggleCategoryAck = useMutation({
    mutationFn: ({ id, autoAck }: { id: string; autoAck: boolean }) =>
      apiRequest(`/categories/${id}`, {
        method: 'PATCH',
        body: JSON.stringify({ auto_ack_enabled: autoAck }),
      }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['categories'] }),
  });

  const previewTemplateMutation = useMutation({
    mutationFn: (id: string) =>
      apiRequest<{ subject: string; body: string }>(`/templates/${id}/preview`, { method: 'POST' }),
    onSuccess: (res) => setPreviewData(res),
  });

  const saveTemplateMutation = useMutation({
    mutationFn: () =>
      apiRequest(`/templates/${editingTemplate!.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ subject_template: tplSubject, body_template: tplBody }),
      }),
    onSuccess: () => {
      setEditingTemplate(null);
      pushToast('success', 'Template updated');
      void queryClient.invalidateQueries({ queryKey: ['templates'] });
    },
  });

  const addCatalogMutation = useMutation({
    mutationFn: () =>
      apiRequest('/settings/catalog', {
        method: 'POST',
        body: JSON.stringify({
          sku: catSku,
          name: catName,
          category: catCategory,
          verified_unit_price: catPrice ? Number(catPrice) : null,
        }),
      }),
    onSuccess: () => {
      setCatSku('');
      setCatName('');
      setCatPrice('');
      pushToast('success', 'Product catalog item saved');
      void queryClient.invalidateQueries({ queryKey: ['catalog'] });
    },
  });

  const tabs: Array<{ key: SettingsTab; label: string; icon: React.ComponentType<{ className?: string }> }> = [
    { key: 'email', label: 'Email Integration', icon: Mail },
    { key: 'ai', label: 'AI & Catalog', icon: Bot },
    { key: 'automation', label: 'Automation', icon: Zap },
    { key: 'templates', label: 'Templates', icon: Sliders },
    { key: 'categories', label: 'Categories', icon: Tag },
    { key: 'company', label: 'Company', icon: Building2 },
    { key: 'security', label: 'Security & Logs', icon: Shield },
  ];

  if (loadingSettings) {
    return <Skeleton className="h-96" />;
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Platform Settings</h1>
        <p className="text-sm text-slate-500">
          Configure official IMAP/SMTP mailboxes, OpenRouter AI models, acknowledgement templates, and security.
        </p>
      </div>

      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3 dark:border-slate-800">
        {tabs.map((t) => (
          <button
            key={t.key}
            onClick={() => setTab(t.key)}
            className={`inline-flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium transition ${
              tab === t.key
                ? 'bg-[#1E3A5F] text-white dark:bg-teal-600'
                : 'text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800'
            }`}
          >
            <t.icon className="h-4 w-4" />
            {t.label}
          </button>
        ))}
      </div>

      {/* EMAIL INTEGRATION TAB */}
      {tab === 'email' && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <Card className="p-5 lg:col-span-7 space-y-4">
            <h2 className="text-base font-semibold">Connect Any Company Mailbox (IMAP & SMTP)</h2>
            <p className="text-xs text-slate-500">
              Any tenant workspace can connect Gmail, Microsoft 365, Zoho, Yahoo, or any custom domain IMAP/SMTP mailbox. Credentials are encrypted with Fernet at rest.
            </p>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
              {(
                [
                  { id: 'gmail', label: 'Gmail' },
                  { id: 'microsoft_365', label: 'Microsoft 365' },
                  { id: 'zoho', label: 'Zoho Mail' },
                  { id: 'yahoo', label: 'Yahoo Mail' },
                  { id: 'custom_imap', label: 'Custom Domain' },
                ] as const
              ).map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => applyProviderPreset(p.id)}
                  className={`rounded-lg border px-2.5 py-2 text-xs font-semibold transition ${
                    presetHint === p.id
                      ? 'border-teal-600 bg-teal-50 text-teal-800 dark:bg-teal-950/40 dark:text-teal-300'
                      : 'border-slate-200 text-slate-600 dark:border-slate-700 dark:text-slate-300'
                  }`}
                >
                  {p.label}
                </button>
              ))}
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label className="text-xs font-medium">Account Label</label>
                <Input className="mt-1" value={accountName} onChange={(e) => setAccountName(e.target.value)} />
              </div>
              <div>
                <label className="text-xs font-medium">Email Address *</label>
                <Input
                  className="mt-1"
                  type="email"
                  placeholder="sales@yourcompany.com"
                  value={emailAddress}
                  onChange={(e) => setEmailAddress(e.target.value)}
                />
              </div>
              <div>
                <label className="text-xs font-medium">Sender Display Name</label>
                <Input className="mt-1" value={senderName} onChange={(e) => setSenderName(e.target.value)} />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="text-xs font-medium">IMAP Folder</label>
                  <Input className="mt-1" value={imapFolder} onChange={(e) => setImapFolder(e.target.value)} />
                </div>
                <div>
                  <label className="text-xs font-medium">Auto-Sync</label>
                  <Select className="mt-1" value={pollingInterval} onChange={(e) => setPollingInterval(e.target.value)}>
                    <option value="15">15s (Fast)</option>
                    <option value="30">30s</option>
                    <option value="60">60s</option>
                  </Select>
                </div>
              </div>
            </div>

            <div className="border-t border-slate-200 pt-3 dark:border-slate-800">
              <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">IMAP Incoming Settings</p>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <Input placeholder="imap.yourdomain.com" value={imapHost} onChange={(e) => setImapHost(e.target.value)} />
                <Input type="number" placeholder="993" value={imapPort} onChange={(e) => setImapPort(e.target.value)} />
                <Select
                  value={imapSecurity}
                  onChange={(e) => setImapSecurity(e.target.value as 'ssl_tls' | 'starttls' | 'none')}
                >
                  <option value="ssl_tls">SSL/TLS</option>
                  <option value="starttls">STARTTLS</option>
                  <option value="none">None</option>
                </Select>
                <Input
                  placeholder="Username (defaults to email)"
                  value={imapUsername}
                  onChange={(e) => setImapUsername(e.target.value)}
                />
                <Input
                  type="password"
                  placeholder="Password or App Password"
                  value={imapPassword}
                  onChange={(e) => setImapPassword(e.target.value)}
                />
              </div>
            </div>

            <div className="border-t border-slate-200 pt-3 dark:border-slate-800">
              <div className="mb-2 flex items-center justify-between">
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">SMTP Outgoing Settings</p>
                <label className="flex items-center gap-1.5 text-xs text-slate-600 dark:text-slate-300">
                  <input
                    type="checkbox"
                    checked={sameSmtpCreds}
                    onChange={(e) => setSameSmtpCreds(e.target.checked)}
                  />
                  Use same username & password as IMAP
                </label>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <Input placeholder="smtp.yourdomain.com" value={smtpHost} onChange={(e) => setSmtpHost(e.target.value)} />
                <Input type="number" placeholder="465" value={smtpPort} onChange={(e) => setSmtpPort(e.target.value)} />
                <Select
                  value={smtpSecurity}
                  onChange={(e) => setSmtpSecurity(e.target.value as 'ssl_tls' | 'starttls' | 'none')}
                >
                  <option value="ssl_tls">SSL/TLS</option>
                  <option value="starttls">STARTTLS</option>
                  <option value="none">None</option>
                </Select>
                <Select
                  value={smtpAuthMethod}
                  onChange={(e) => setSmtpAuthMethod(e.target.value as 'password' | 'oauth2')}
                >
                  <option value="password">Password / App Password</option>
                  <option value="oauth2">OAuth 2.0 (XOAUTH2)</option>
                </Select>
                {!sameSmtpCreds && smtpAuthMethod === 'password' && (
                  <>
                    <Input
                      placeholder="SMTP Username (defaults to email)"
                      value={smtpUsername}
                      onChange={(e) => setSmtpUsername(e.target.value)}
                    />
                    <Input
                      type="password"
                      placeholder="SMTP Password"
                      value={smtpPassword}
                      onChange={(e) => setSmtpPassword(e.target.value)}
                    />
                  </>
                )}
                {smtpAuthMethod === 'oauth2' && (
                  <Input
                    className="sm:col-span-2"
                    type="password"
                    placeholder="OAuth2 Access Token"
                    value={oauthToken}
                    onChange={(e) => setOauthToken(e.target.value)}
                  />
                )}
              </div>
            </div>

            <label className="flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
              <input
                type="checkbox"
                checked={testBeforeSave}
                onChange={(e) => setTestBeforeSave(e.target.checked)}
              />
              Test IMAP & SMTP connection before saving
            </label>

            {connectError && (
              <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300">
                {connectError}
              </div>
            )}

            {testResult && (
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs space-y-1 dark:border-slate-700 dark:bg-slate-800">
                <p className={testResult.imap_ok ? 'text-emerald-700' : 'text-red-600'}>
                  IMAP: {testResult.imap_message}
                </p>
                <p className={testResult.smtp_ok ? 'text-emerald-700' : 'text-red-600'}>
                  SMTP: {testResult.smtp_message}
                </p>
              </div>
            )}

            {isAdmin && (
              <div className="flex flex-wrap gap-2">
                <Button
                  variant="outline"
                  disabled={!emailAddress || testConnectionMutation.isPending}
                  onClick={() => testConnectionMutation.mutate()}
                >
                  {testConnectionMutation.isPending ? 'Testing...' : 'Test Connection'}
                </Button>
                <Button
                  disabled={!emailAddress || connectMailboxMutation.isPending}
                  onClick={() => connectMailboxMutation.mutate()}
                >
                  {connectMailboxMutation.isPending ? 'Saving...' : 'Save & Connect Mailbox'}
                </Button>
              </div>
            )}
          </Card>

          <Card className="p-5 lg:col-span-5 space-y-3">
            <h2 className="text-base font-semibold">Connected Mailboxes</h2>
            {accounts.length === 0 ? (
              <p className="text-sm text-slate-500">No mailboxes connected yet.</p>
            ) : (
              <div className="space-y-3">
                {accounts.map((acc) => (
                  <div key={acc.id} className="rounded-lg border border-slate-200 p-3 text-xs space-y-2 dark:border-slate-800">
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="text-sm font-semibold text-slate-900 dark:text-white">{acc.account_name}</p>
                        <p className="text-slate-500">{acc.email_address}</p>
                      </div>
                      <Badge tone={acc.connection_status === 'connected' ? 'green' : acc.connection_status === 'error' ? 'red' : 'orange'}>
                        {acc.connection_status}
                      </Badge>
                    </div>
                    <p className="text-slate-500">
                      IMAP: {acc.imap_host}:{acc.imap_port} • SMTP: {acc.smtp_host}:{acc.smtp_port}
                    </p>
                    <p className="text-slate-400">
                      Last synced: {acc.last_synced_at ? new Date(acc.last_synced_at).toLocaleString() : 'Pending'} • UID: {acc.last_uid_synced}
                    </p>
                    {acc.last_error && <p className="text-red-600">{acc.last_error}</p>}
                    <div className="flex flex-wrap gap-2">
                      {isAdmin && acc.provider === 'gmail' && (
                        <Button size="sm" variant="outline" disabled={acc.gmail_send_connected} onClick={() => void connectGoogleSending(acc.id)}>
                          {acc.gmail_send_connected ? 'Gmail sending connected' : 'Connect Gmail sending'}
                        </Button>
                      )}
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={syncNowMutation.isPending}
                        onClick={() => syncNowMutation.mutate(acc.id)}
                      >
                        <RefreshCw className="h-3.5 w-3.5" /> Sync Now
                      </Button>
                      {isAdmin && (
                        <Button size="sm" variant="danger" onClick={() => deleteAccountMutation.mutate(acc.id)}>
                          <Trash2 className="h-3.5 w-3.5" /> Remove
                        </Button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}

      {/* AI & CATALOG TAB */}
      {tab === 'ai' && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card className="p-5 space-y-4">
            <h2 className="text-base font-semibold">OpenRouter AI Configuration</h2>
            <p className="text-xs text-slate-500">
              API keys are encrypted at rest on the backend and never exposed to the browser.{' '}
              {settings?.has_openrouter_api_key ? `Current key: ${settings.openrouter_api_key_masked}` : 'No key configured yet.'}
            </p>
            <div>
              <label className="text-xs font-medium">OpenRouter API Key (leave blank to keep existing)</label>
              <Input
                className="mt-1"
                type="password"
                placeholder="sk-or-v1-..."
                value={openrouterKey}
                onChange={(e) => setOpenrouterKey(e.target.value)}
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-xs font-medium">Model ID</label>
                <Input className="mt-1" value={aiModel} onChange={(e) => setAiModel(e.target.value)} />
              </div>
              <div>
                <label className="text-xs font-medium">Temperature</label>
                <Input className="mt-1" type="number" step="0.05" value={aiTemp} onChange={(e) => setAiTemp(e.target.value)} />
              </div>
              <div>
                <label className="text-xs font-medium">Max Tokens</label>
                <Input className="mt-1" type="number" value={aiMaxTokens} onChange={(e) => setAiMaxTokens(e.target.value)} />
              </div>
              <div>
                <label className="text-xs font-medium">Confidence Threshold</label>
                <Input className="mt-1" type="number" step="0.05" value={aiThreshold} onChange={(e) => setAiThreshold(e.target.value)} />
              </div>
            </div>
            <div className="space-y-2 text-sm">
              <label className="flex items-center gap-2">
                <input type="checkbox" checked={aiClassifyEnabled} onChange={(e) => setAiClassifyEnabled(e.target.checked)} />
                Enable AI Email Classification & Requirement Extraction
              </label>
              <label className="flex items-center gap-2">
                <input type="checkbox" checked={aiReplyEnabled} onChange={(e) => setAiReplyEnabled(e.target.checked)} />
                Enable AI Reply Assistant
              </label>
            </div>
            {isAdmin && (
              <Button onClick={() => saveAiMutation.mutate()} disabled={saveAiMutation.isPending}>
                Save AI Settings
              </Button>
            )}
          </Card>

          <Card className="p-5 space-y-4">
            <h2 className="text-base font-semibold">Verified Product Catalog (Used by Reply Assistant)</h2>
            {isAdmin && (
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                <Input placeholder="SKU" value={catSku} onChange={(e) => setCatSku(e.target.value)} />
                <Input placeholder="Product Name" value={catName} onChange={(e) => setCatName(e.target.value)} />
                <Input placeholder="Category" value={catCategory} onChange={(e) => setCatCategory(e.target.value)} />
                <div className="flex gap-1">
                  <Input placeholder="Price" type="number" value={catPrice} onChange={(e) => setCatPrice(e.target.value)} />
                  <Button size="sm" disabled={!catSku || !catName} onClick={() => addCatalogMutation.mutate()}>
                    <Plus className="h-4 w-4" />
                  </Button>
                </div>
              </div>
            )}
            <div className="divide-y divide-slate-100 text-xs dark:divide-slate-800">
              {catalog.map((item) => (
                <div key={item.id} className="flex items-center justify-between py-2">
                  <div>
                    <p className="font-semibold text-slate-900 dark:text-white">
                      {item.sku} – {item.name}
                    </p>
                    <p className="text-slate-500">{item.category}</p>
                  </div>
                  <Badge tone="teal">
                    {item.verified_unit_price != null ? `${item.currency} ${item.verified_unit_price}/${item.unit}` : 'Quote'}
                  </Badge>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}

      {/* AUTOMATION TAB */}
      {tab === 'automation' && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card className="p-5 space-y-4">
            <h2 className="text-base font-semibold">Global Automation Safeguards</h2>
            <div>
              <label className="text-xs font-medium">Acknowledgement Sender Display Name</label>
              <Input className="mt-1" value={ackDisplayName} onChange={(e) => setAckDisplayName(e.target.value)} />
            </div>
            <div className="space-y-2.5 text-sm">
              <label className="flex items-center gap-2">
                <input type="checkbox" checked={autoAckEnabled} onChange={(e) => setAutoAckEnabled(e.target.checked)} />
                Automatically send customer acknowledgement emails
              </label>
              <label className="flex items-center gap-2">
                <input type="checkbox" checked={spamProtection} onChange={(e) => setSpamProtection(e.target.checked)} />
                Never acknowledge spam, bounces, or automated notifications
              </label>
              <label className="flex items-center gap-2">
                <input type="checkbox" checked={dupProtection} onChange={(e) => setDupProtection(e.target.checked)} />
                Strict duplicate Message-ID protection
              </label>
              <label className="flex items-center gap-2">
                <input type="checkbox" checked={humanApproval} onChange={(e) => setHumanApproval(e.target.checked)} />
                Require human approval before sending AI-generated quotations/replies
              </label>
            </div>
            {isAdmin && <Button onClick={() => saveAutomationMutation.mutate()}>Save Automation Settings</Button>}
          </Card>

          <Card className="p-5 space-y-3">
            <h2 className="text-base font-semibold">Active Automation Rules ({rules.length})</h2>
            <div className="space-y-2">
              {rules.map((r) => (
                <div key={r.id} className="rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-sm">{r.name}</span>
                    <Badge tone={r.is_active ? 'green' : 'neutral'}>{r.is_active ? 'Active' : 'Disabled'}</Badge>
                  </div>
                  {r.description && <p className="mt-1 text-slate-500">{r.description}</p>}
                  <p className="mt-1 text-slate-500">
                    Ack: {r.send_acknowledgement ? 'Yes' : 'No'} • Escalate Urgent: {r.escalate_if_urgent ? 'Yes' : 'No'}
                  </p>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}

      {/* TEMPLATES TAB */}
      {tab === 'templates' && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="lg:col-span-7 space-y-3">
            {templates.map((t) => (
              <Card key={t.id} className="p-4 space-y-2">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="font-semibold text-sm">{t.name}</p>
                    <p className="text-xs text-slate-500">
                      {t.category_match || t.purpose_match || 'Default Fallback'}
                    </p>
                  </div>
                  <div className="flex gap-2">
                    <Button size="sm" variant="outline" onClick={() => previewTemplateMutation.mutate(t.id)}>
                      <Eye className="h-3.5 w-3.5" /> Preview
                    </Button>
                    {isAdmin && (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => {
                          setEditingTemplate(t);
                          setTplSubject(t.subject_template);
                          setTplBody(t.body_template);
                        }}
                      >
                        Edit
                      </Button>
                    )}
                  </div>
                </div>
                <p className="text-xs font-medium text-slate-700 dark:text-slate-300">Subject: {t.subject_template}</p>
                <p className="whitespace-pre-wrap text-xs text-slate-500 line-clamp-4">{t.body_template}</p>
              </Card>
            ))}
          </div>

          <div className="lg:col-span-5 space-y-4">
            {editingTemplate && (
              <Card className="p-5 space-y-3">
                <h3 className="text-sm font-semibold">Edit Template: {editingTemplate.name}</h3>
                <Input value={tplSubject} onChange={(e) => setTplSubject(e.target.value)} />
                <Textarea rows={8} value={tplBody} onChange={(e) => setTplBody(e.target.value)} />
                <div className="flex gap-2">
                  <Button size="sm" onClick={() => saveTemplateMutation.mutate()}>
                    Save Template
                  </Button>
                  <Button size="sm" variant="outline" onClick={() => setEditingTemplate(null)}>
                    Cancel
                  </Button>
                </div>
              </Card>
            )}
            {previewData && (
              <Card className="p-5 space-y-2">
                <h3 className="text-sm font-semibold text-teal-700">Rendered Acknowledgement Preview</h3>
                <p className="text-xs font-semibold">Subject: {previewData.subject}</p>
                <div className="rounded-lg bg-slate-50 p-3 whitespace-pre-wrap text-xs dark:bg-slate-800">
                  {previewData.body}
                </div>
              </Card>
            )}
          </div>
        </div>
      )}

      {/* CATEGORIES TAB */}
      {tab === 'categories' && (
        <Card className="p-5 space-y-4">
          {isAdmin && (
            <div className="flex flex-wrap gap-2 items-center">
              <Input
                className="max-w-xs"
                placeholder="New category name"
                value={newCatName}
                onChange={(e) => setNewCatName(e.target.value)}
              />
              <Select
                className="w-40"
                value={newCatType}
                onChange={(e) => setNewCatType(e.target.value as 'product' | 'purpose')}
              >
                <option value="product">Product Category</option>
                <option value="purpose">Email Purpose</option>
              </Select>
              <Button disabled={!newCatName.trim()} onClick={() => createCategoryMutation.mutate()}>
                <Plus className="h-4 w-4" /> Add Category
              </Button>
            </div>
          )}

          <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
            {(['product', 'purpose'] as const).map((ctype) => (
              <div key={ctype} className="space-y-2">
                <h3 className="text-sm font-semibold capitalize">{ctype} Categories</h3>
                <div className="divide-y divide-slate-100 rounded-lg border border-slate-200 dark:divide-slate-800 dark:border-slate-800">
                  {categories
                    .filter((c) => c.category_type === ctype)
                    .map((c) => (
                      <div key={c.id} className="flex items-center justify-between px-3 py-2 text-xs">
                        <span className="font-medium">{c.name}</span>
                        {ctype === 'purpose' && isAdmin && (
                          <label className="flex items-center gap-1.5 text-slate-500">
                            <input
                              type="checkbox"
                              checked={c.auto_ack_enabled}
                              onChange={(e) => toggleCategoryAck.mutate({ id: c.id, autoAck: e.target.checked })}
                            />
                            Auto-Ack
                          </label>
                        )}
                      </div>
                    ))}
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* COMPANY TAB */}
      {tab === 'company' && (
        <Card className="p-5 max-w-2xl space-y-4">
          <h2 className="text-base font-semibold">Company Profile & Email Signature</h2>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="text-xs font-medium">Company Name</label>
              <Input className="mt-1" value={companyName} onChange={(e) => setCompanyName(e.target.value)} />
            </div>
            <div>
              <label className="text-xs font-medium">Website</label>
              <Input className="mt-1" value={companyWebsite} onChange={(e) => setCompanyWebsite(e.target.value)} />
            </div>
            <div>
              <label className="text-xs font-medium">Contact Email</label>
              <Input className="mt-1" value={companyEmail} onChange={(e) => setCompanyEmail(e.target.value)} />
            </div>
            <div>
              <label className="text-xs font-medium">Contact Phone</label>
              <Input className="mt-1" value={companyPhone} onChange={(e) => setCompanyPhone(e.target.value)} />
            </div>
          </div>
          <div>
            <label className="text-xs font-medium">Address</label>
            <Input className="mt-1" value={companyAddress} onChange={(e) => setCompanyAddress(e.target.value)} />
          </div>
          <div>
            <label className="text-xs font-medium">Default Outgoing Signature</label>
            <Textarea className="mt-1" rows={4} value={companySignature} onChange={(e) => setCompanySignature(e.target.value)} />
          </div>
          {isAdmin && (
            <Button onClick={() => saveCompanyMutation.mutate()} disabled={saveCompanyMutation.isPending}>
              Save Company Profile
            </Button>
          )}
        </Card>
      )}

      {/* SECURITY & LOGS TAB */}
      {tab === 'security' && (
        <Card className="p-5 space-y-4">
          <h2 className="text-base font-semibold">Security & Audit Logs</h2>
          <div className="divide-y divide-slate-100 text-xs dark:divide-slate-800">
            {auditLogs.map((log) => (
              <div key={log.id} className="flex items-center justify-between py-2.5">
                <div className="flex items-center gap-2 min-w-0">
                  <Badge tone={log.level === 'error' ? 'red' : log.level === 'warning' ? 'orange' : 'teal'}>
                    {log.event_type}
                  </Badge>
                  <span className="truncate">{log.message}</span>
                </div>
                <span className="text-slate-400 shrink-0 ml-2">{new Date(log.created_at).toLocaleString()}</span>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
