import React, { useEffect, useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  Activity,
  Building2,
  FileSpreadsheet,
  Inbox,
  LayoutDashboard,
  LogOut,
  Mail,
  Menu,
  Moon,
  Package,
  Settings,
  Sun,
  Users,
  UserCheck,
  X,
} from 'lucide-react';
import { useAuth } from '@/contexts/AuthContext';
import { Badge, cn } from '@/components/ui';

export function AppLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [darkMode, setDarkMode] = useState(() => localStorage.getItem('maildesk_theme') === 'dark');

  useEffect(() => {
    const root = document.documentElement;
    if (darkMode) {
      root.classList.add('dark');
      localStorage.setItem('maildesk_theme', 'dark');
    } else {
      root.classList.remove('dark');
      localStorage.setItem('maildesk_theme', 'light');
    }
  }, [darkMode]);

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const navItems = [
    { to: '/', label: 'Dashboard', icon: LayoutDashboard, roles: ['owner', 'admin', 'manager', 'employee'] },
    { to: '/inbox', label: 'Email Inbox', icon: Inbox, roles: ['owner', 'admin', 'manager', 'employee'] },
    { to: '/catalog', label: 'Product Catalog', icon: Package, roles: ['owner', 'admin', 'manager', 'employee'] },
    { to: '/quotations', label: 'Quotations', icon: FileSpreadsheet, roles: ['owner', 'admin', 'manager', 'employee'] },
    { to: '/customers', label: 'Customers', icon: Users, roles: ['owner', 'admin', 'manager', 'employee'] },
    { to: '/employees', label: 'Team & Workload', icon: UserCheck, roles: ['owner', 'admin', 'manager', 'employee'] },
    { to: '/health', label: 'System Health', icon: Activity, roles: ['owner', 'admin', 'manager', 'employee'] },
    { to: '/settings', label: 'Settings', icon: Settings, roles: ['owner', 'admin', 'manager'] },
  ];

  const filteredNav = navItems.filter((item) => !user || item.roles.includes(user.role));

  const sidebarContent = (
    <div className="flex h-full flex-col bg-[#0F1C32] text-slate-200">
      <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-teal-600 text-white shadow-sm">
            <Building2 className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-semibold tracking-tight text-white">Industrial AI</p>
            <p className="text-[11px] font-medium text-teal-400">MailDesk Platform</p>
          </div>
        </div>
        <button className="lg:hidden text-slate-400 hover:text-white" onClick={() => setMobileOpen(false)}>
          <X className="h-5 w-5" />
        </button>
      </div>

      <div className="px-4 py-3 border-b border-slate-800/80">
        <p className="text-[11px] uppercase tracking-wider text-slate-400">Workspace</p>
        <p className="mt-0.5 truncate text-sm font-medium text-white">{user?.company_name}</p>
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
        {filteredNav.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === '/'}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              cn(
                'flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors',
                isActive
                  ? 'bg-teal-600/20 text-teal-300 border border-teal-500/30'
                  : 'text-slate-300 hover:bg-slate-800/70 hover:text-white'
              )
            }
          >
            <item.icon className="h-4 w-4 shrink-0" />
            <span>{item.label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-slate-800 p-4 space-y-3">
        <div className="flex items-center justify-between">
          <div className="min-w-0">
            <p className="truncate text-sm font-medium text-white">{user?.full_name}</p>
            <p className="truncate text-xs text-slate-400">{user?.email}</p>
          </div>
          <Badge tone="teal" className="uppercase text-[10px]">
            {user?.role}
          </Badge>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setDarkMode(!darkMode)}
            className="flex flex-1 items-center justify-center gap-1.5 rounded-lg border border-slate-700 px-2.5 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
          >
            {darkMode ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
            {darkMode ? 'Light' : 'Dark'}
          </button>
          <button
            onClick={handleLogout}
            className="flex flex-1 items-center justify-center gap-1.5 rounded-lg border border-slate-700 px-2.5 py-1.5 text-xs text-slate-300 hover:bg-red-950/60 hover:text-red-300 hover:border-red-800"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign Out
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50 dark:bg-slate-950">
      {/* Desktop sidebar */}
      <aside className="hidden w-64 shrink-0 lg:block">{sidebarContent}</aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div className="w-64 shrink-0">{sidebarContent}</div>
          <div className="flex-1 bg-slate-950/60" onClick={() => setMobileOpen(false)} />
        </div>
      )}

      {/* Main workspace */}
      <div className="flex flex-1 flex-col min-w-0 overflow-hidden">
        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 lg:hidden dark:border-slate-800 dark:bg-slate-900">
          <button onClick={() => setMobileOpen(true)} className="text-slate-600 dark:text-slate-300">
            <Menu className="h-6 w-6" />
          </button>
          <span className="text-sm font-semibold text-slate-900 dark:text-white">Industrial AI MailDesk</span>
          <Badge tone="teal" className="uppercase text-[10px]">
            {user?.role}
          </Badge>
        </header>

        <main className="flex-1 overflow-y-auto p-4 md:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
