import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Building2, Lock, Mail, ShieldCheck } from 'lucide-react';
import { useAuth } from '@/contexts/AuthContext';
import { useToast } from '@/contexts/ToastContext';
import { Button, Card, Input } from '@/components/ui';

const loginSchema = z.object({
  email: z.string().email('Enter a valid email address'),
  password: z.string().min(6, 'Password must be at least 6 characters'),
});

const registerSchema = z.object({
  companyName: z.string().min(2, 'Company name is required'),
  fullName: z.string().min(2, 'Full name is required'),
  email: z.string().email('Enter a valid work email'),
  password: z.string().min(8, 'Password must be at least 8 characters'),
});

type LoginForm = z.infer<typeof loginSchema>;
type RegisterForm = z.infer<typeof registerSchema>;

export function LoginPage() {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const { login, registerCompany } = useAuth();
  const { pushToast } = useToast();
  const navigate = useNavigate();

  const loginForm = useForm<LoginForm>({ resolver: zodResolver(loginSchema) });
  const regForm = useForm<RegisterForm>({ resolver: zodResolver(registerSchema) });

  const onLogin = async (values: LoginForm) => {
    try {
      await login(values.email, values.password);
      pushToast('success', 'Signed in successfully');
      navigate('/');
    } catch (err) {
      pushToast('error', 'Authentication failed', err instanceof Error ? err.message : 'Invalid credentials');
    }
  };

  const onRegister = async (values: RegisterForm) => {
    try {
      await registerCompany(values.companyName, values.fullName, values.email, values.password);
      pushToast('success', 'Company workspace created', 'Default industrial categories & templates provisioned');
      navigate('/');
    } catch (err) {
      pushToast('error', 'Registration failed', err instanceof Error ? err.message : 'Could not create workspace');
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-100 px-4 py-10 dark:bg-slate-950">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-[#0F1C32] text-teal-400 shadow-md">
            <Building2 className="h-6 w-6" />
          </div>
          <h1 className="mt-4 text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Industrial AI MailDesk
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            B2B Industrial Email Classification, Enquiry Automation & Quotation Workspace
          </p>
        </div>

        <Card className="p-6">
          <div className="mb-5 grid grid-cols-2 rounded-lg bg-slate-100 p-1 dark:bg-slate-800">
            <button
              type="button"
              onClick={() => setMode('login')}
              className={`rounded-md py-1.5 text-sm font-medium transition ${
                mode === 'login'
                  ? 'bg-white text-slate-900 shadow-sm dark:bg-slate-900 dark:text-white'
                  : 'text-slate-600 dark:text-slate-400'
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => setMode('register')}
              className={`rounded-md py-1.5 text-sm font-medium transition ${
                mode === 'register'
                  ? 'bg-white text-slate-900 shadow-sm dark:bg-slate-900 dark:text-white'
                  : 'text-slate-600 dark:text-slate-400'
              }`}
            >
              Create Company
            </button>
          </div>

          {mode === 'login' ? (
            <form key="login-form" onSubmit={loginForm.handleSubmit(onLogin)} className="space-y-4">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700 dark:text-slate-300">Work Email</label>
                <div className="relative">
                  <Mail className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                  <Input className="pl-9" type="email" placeholder="owner@company.com" {...loginForm.register('email')} />
                </div>
                {loginForm.formState.errors.email && (
                  <p className="mt-1 text-xs text-red-600">{loginForm.formState.errors.email.message}</p>
                )}
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700 dark:text-slate-300">Password</label>
                <div className="relative">
                  <Lock className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                  <Input className="pl-9" type="password" placeholder="••••••••" {...loginForm.register('password')} />
                </div>
                {loginForm.formState.errors.password && (
                  <p className="mt-1 text-xs text-red-600">{loginForm.formState.errors.password.message}</p>
                )}
              </div>

              <Button type="submit" className="w-full" disabled={loginForm.formState.isSubmitting}>
                {loginForm.formState.isSubmitting ? 'Signing in...' : 'Sign In to Workspace'}
              </Button>
            </form>
          ) : (
            <form key="register-form" onSubmit={regForm.handleSubmit(onRegister)} className="space-y-4">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700 dark:text-slate-300">Company Name</label>
                <Input placeholder="PTC Trade System" {...regForm.register('companyName')} />
                {regForm.formState.errors.companyName && (
                  <p className="mt-1 text-xs text-red-600">{regForm.formState.errors.companyName.message}</p>
                )}
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700 dark:text-slate-300">Owner Full Name</label>
                <Input placeholder="Arjun Mehta" {...regForm.register('fullName')} />
                {regForm.formState.errors.fullName && (
                  <p className="mt-1 text-xs text-red-600">{regForm.formState.errors.fullName.message}</p>
                )}
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700 dark:text-slate-300">Owner Email</label>
                <Input type="email" placeholder="owner@ptctrade.com" {...regForm.register('email')} />
                {regForm.formState.errors.email && (
                  <p className="mt-1 text-xs text-red-600">{regForm.formState.errors.email.message}</p>
                )}
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700 dark:text-slate-300">Password</label>
                <Input type="password" placeholder="Minimum 8 characters" {...regForm.register('password')} />
                {regForm.formState.errors.password && (
                  <p className="mt-1 text-xs text-red-600">{regForm.formState.errors.password.message}</p>
                )}
              </div>
              <Button type="submit" variant="secondary" className="w-full" disabled={regForm.formState.isSubmitting}>
                {regForm.formState.isSubmitting ? 'Creating workspace...' : 'Create Enterprise Workspace'}
              </Button>
            </form>
          )}

          <div className="mt-5 flex items-center justify-center gap-1.5 border-t border-slate-100 pt-4 text-xs text-slate-500 dark:border-slate-800">
            <ShieldCheck className="h-4 w-4 text-teal-600" />
            <span>Tenant-isolated RBAC & encrypted credential storage</span>
          </div>
        </Card>
      </div>
    </div>
  );
}
