import React, { useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  BarChart3,
  BookOpen,
  Bot,
  CheckSquare,
  Cpu,
  FileSearch,
  Globe,
  HardDrive,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  QrCode,
  ScrollText,
  ServerCog,
  Settings,
  Shield,
  Sun,
  Ticket,
  UserCog,
  Users,
  X,
} from 'lucide-react';
import { BrandMark } from '../components/BrandMark';
import { FloatingCopilotWidget } from '../components/FloatingCopilotWidget';
import { useI18n } from '../i18n';
import { useAuth } from '../stores/AuthContext';
import { useTheme } from '../stores/ThemeContext';

interface NavGroup {
  labelKey: 'navMain' | 'navItOps' | 'navSecurity' | 'navGovernance' | 'navAdmin';
  items: {
    to: string;
    labelKey:
      | 'dashboard'
      | 'chatbot'
      | 'orchestrator'
      | 'itOpsCenter'
      | 'helpdesk'
      | 'assets'
      | 'qrScanner'
      | 'securityCenter'
      | 'vulnerabilities'
      | 'knowledgeBase'
      | 'approvals'
      | 'agentHistory'
      | 'reports'
      | 'users'
      | 'roles'
      | 'auditLog'
      | 'settings';
    icon: React.FC<{ className?: string }>;
    prominent?: boolean;
    badge?: number;
  }[];
}

export const EnterpriseLayout: React.FC = () => {
  const { t, lang, setLang } = useI18n();
  const { theme, toggleTheme } = useTheme();
  const { user, pendingApprovalCount, openTicketCount, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const pendingCount = pendingApprovalCount;

  const navGroups: NavGroup[] = [
    {
      labelKey: 'navMain',
      items: [
        { to: '/dashboard', labelKey: 'dashboard', icon: LayoutDashboard },
        { to: '/chat', labelKey: 'chatbot', icon: Bot },
        { to: '/orchestrator', labelKey: 'orchestrator', icon: Cpu },
      ],
    },
    {
      labelKey: 'navItOps',
      items: [
        { to: '/it-ops', labelKey: 'itOpsCenter', icon: ServerCog },
        { to: '/helpdesk', labelKey: 'helpdesk', icon: Ticket, badge: openTicketCount },
        { to: '/assets', labelKey: 'assets', icon: HardDrive },
        { to: '/qr-scanner', labelKey: 'qrScanner', icon: QrCode },
        { to: '/knowledge-base', labelKey: 'knowledgeBase', icon: BookOpen },
      ],
    },
    {
      labelKey: 'navSecurity',
      items: [
        { to: '/security', labelKey: 'securityCenter', icon: Shield },
        { to: '/security/vulnerabilities', labelKey: 'vulnerabilities', icon: FileSearch },
      ],
    },
    {
      labelKey: 'navGovernance',
      items: [
        {
          to: '/approvals',
          labelKey: 'approvals',
          icon: CheckSquare,
          prominent: true,
          badge: pendingCount,
        },
        { to: '/agents/history', labelKey: 'agentHistory', icon: History },
        { to: '/reports', labelKey: 'reports', icon: BarChart3 },
      ],
    },
    {
      labelKey: 'navAdmin',
      items: [
        { to: '/admin/users', labelKey: 'users', icon: Users },
        { to: '/admin/roles', labelKey: 'roles', icon: UserCog },
        { to: '/admin/audit-logs', labelKey: 'auditLog', icon: ScrollText },
        { to: '/admin/settings', labelKey: 'settings', icon: Settings },
      ],
    },
  ];

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const sidebarContent = (
    <div className="guardian-sidebar flex h-full flex-col text-slate-200">
      {/* Brand Header */}
      <div className="relative flex flex-col items-center px-4 pb-4 pt-6 text-center">
        <button
          type="button"
          onClick={() => setSidebarOpen(false)}
          className="absolute right-3 top-3 rounded-lg p-1 text-slate-400 hover:bg-white/10 hover:text-white lg:hidden"
          aria-label="Close sidebar"
        >
          <X className="h-4 w-4" />
        </button>
        <BrandMark size="xl" />
        <p className="mt-3 text-[15px] font-semibold tracking-[-0.015em] text-white">
          {t.appName}
        </p>
        <p className="mt-0.5 font-mono text-[10px] tracking-[0.1em] text-cyanBrand/90">
          V2.0 · CONTROL
        </p>
      </div>

      {/* Hairline divider */}
      <div className="mx-4 h-px bg-white/[0.08]" />

      {/* Signature HITL Safety Interlock Shortcut */}
      <div className="px-3.5 pt-3.5">
        <NavLink
          to="/approvals"
          onClick={() => setSidebarOpen(false)}
          className="group flex items-center justify-between rounded-[12px] border border-warningBrand/35 bg-warningBrand/[0.11] px-3 py-2.5 text-[12px] font-medium text-amber-200 transition hover:border-warningBrand/60 hover:bg-warningBrand/[0.18]"
          style={{ boxShadow: 'inset 0 1px 0 rgba(255,255,255,0.08)' }}
        >
          <span className="flex items-center gap-2">
            <CheckSquare className="h-4 w-4 text-warningBrand" />
            <span>{t.approvals}</span>
          </span>
          <span className="tabular-nums rounded-full bg-warningBrand px-2 py-[1px] text-[10.5px] font-bold text-navy shadow-sm">
            {pendingCount}
          </span>
        </NavLink>
      </div>

      {/* Navigation Groups */}
      <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
        {navGroups.map((group) => (
          <div key={group.labelKey}>
            <p className="mb-1.5 px-2.5 text-[10px] font-semibold uppercase tracking-[0.09em] text-slate-400/75">
              {t[group.labelKey]}
            </p>
            <div className="space-y-[2px]">
              {group.items.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    onClick={() => setSidebarOpen(false)}
                    className={({ isActive }) =>
                      `group relative flex items-center justify-between rounded-[10px] px-2.5 py-[7px] text-[13px] font-medium transition-all duration-150 ${
                        isActive
                          ? 'bg-white/[0.11] text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.12)]'
                          : item.prominent
                            ? 'text-amber-200/90 hover:bg-white/[0.07] hover:text-amber-100'
                            : 'text-slate-300/85 hover:bg-white/[0.06] hover:text-white'
                      }`
                    }
                  >
                    {({ isActive }) => (
                      <>
                        {isActive && (
                          <span className="absolute left-0 top-1/2 h-4 w-[2.5px] -translate-y-1/2 rounded-full bg-gradient-to-b from-cyanBrand to-emeraldBrand" />
                        )}
                        <span className="flex items-center gap-2.5 truncate">
                          <Icon
                            className={`h-[16px] w-[16px] shrink-0 stroke-[1.85] transition-colors ${
                              isActive
                                ? 'text-cyanBrand'
                                : 'text-slate-400 group-hover:text-slate-200'
                            }`}
                          />
                          <span className="truncate">{t[item.labelKey]}</span>
                        </span>
                        {typeof item.badge === 'number' && item.badge > 0 && (
                          <span
                            className={`tabular-nums rounded-full px-1.5 py-[1px] text-[10px] font-bold ${
                              item.prominent
                                ? 'bg-warningBrand text-navy'
                                : 'bg-cyanBrand text-navy'
                            }`}
                          >
                            {item.badge}
                          </span>
                        )}
                      </>
                    )}
                  </NavLink>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      {/* Bottom Guardrail Capsule & Sign Out */}
      <div className="border-t border-white/[0.08] p-3">
        <div className="mb-2 flex items-center justify-between rounded-[10px] border border-emeraldBrand/25 bg-emeraldBrand/[0.09] px-3 py-2 text-[11px]">
          <span className="flex items-center gap-2 text-emerald-100/90">
            <span className="guardian-pulse h-1.5 w-1.5 rounded-full bg-emeraldBrand-light" />
            HITL Guardrail
          </span>
          <span className="font-mono text-[10px] font-semibold tracking-wider text-emeraldBrand-light">
            ACTIVE
          </span>
        </div>
        <button
          type="button"
          onClick={handleLogout}
          className="flex w-full items-center gap-2 rounded-[10px] px-2.5 py-2 text-[13px] font-medium text-slate-300/85 transition hover:bg-dangerBrand/15 hover:text-red-300"
        >
          <LogOut className="h-4 w-4 stroke-[1.8]" />
          <span>{t.logout}</span>
        </button>
      </div>
    </div>
  );

  return (
    <div className="guardian-canvas flex h-screen overflow-hidden">
      {/* Desktop Sidebar */}
      <aside className="hidden w-[252px] shrink-0 lg:block">{sidebarContent}</aside>

      {/* Mobile Drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-navy-dark/60 backdrop-blur-sm"
            onClick={() => setSidebarOpen(false)}
          />
          <aside className="relative z-10 w-[260px] max-w-[84vw] shadow-2xl">{sidebarContent}</aside>
        </div>
      )}

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        {/* Frosted Precision Topbar */}
        <header className="guardian-topbar flex h-[60px] shrink-0 items-center justify-between px-4 lg:px-7">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="rounded-[10px] p-2 text-slate-600 transition hover:bg-navy/[0.06] dark:text-slate-300 dark:hover:bg-white/[0.08] lg:hidden"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="hidden items-center gap-2.5 sm:flex">
              <span className="inline-flex h-2 w-2 rounded-full bg-emeraldBrand shadow-[0_0_0_3px_rgba(21,157,121,0.18)]" />
              <span className="text-[12px] font-medium tracking-[0.01em] text-navy/75 dark:text-slate-300">
                STD PRODUCTION
              </span>
              <span className="text-slate-300 dark:text-slate-600">/</span>
              <span className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                IT &amp; CYBERSECURITY
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {/* Segmented Pill Controls */}
            <div className="flex items-center rounded-full border border-navy/[0.09] bg-white/70 p-[3px] shadow-sm backdrop-blur dark:border-white/[0.1] dark:bg-white/[0.05]">
              <button
                type="button"
                onClick={() => setLang(lang === 'th' ? 'en' : 'th')}
                className="flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-semibold text-navy transition hover:bg-navy/[0.06] dark:text-slate-200 dark:hover:bg-white/[0.08]"
                title="Switch language"
              >
                <Globe className="h-3.5 w-3.5 text-slate-500 dark:text-slate-400" />
                <span>{lang.toUpperCase()}</span>
              </button>
              <span className="mx-0.5 h-3.5 w-px bg-navy/[0.09] dark:bg-white/[0.1]" />
              <button
                type="button"
                onClick={toggleTheme}
                className="rounded-full p-1.5 text-navy transition hover:bg-navy/[0.06] dark:text-slate-200 dark:hover:bg-white/[0.08]"
                title={theme === 'light' ? t.darkMode : t.lightMode}
                aria-label="Toggle theme"
              >
                {theme === 'light' ? (
                  <Moon className="h-3.5 w-3.5 text-slate-600" />
                ) : (
                  <Sun className="h-3.5 w-3.5 text-warningBrand" />
                )}
              </button>
            </div>

            {/* User Identity Capsule */}
            <div className="flex items-center gap-2.5 rounded-full border border-navy/[0.09] bg-white/80 py-1 pl-1.5 pr-3.5 shadow-sm backdrop-blur dark:border-white/[0.1] dark:bg-white/[0.05]">
              <div
                className="flex h-7 w-7 items-center justify-center rounded-full text-[11px] font-semibold text-white"
                style={{
                  background: 'linear-gradient(145deg, #10233F 0%, #1B3A66 100%)',
                  boxShadow: 'inset 0 1px 0 rgba(255,255,255,0.22)',
                }}
              >
                {(user?.employee_name || 'U').charAt(0).toUpperCase()}
              </div>
              <div className="hidden text-left sm:block">
                <p className="text-[12px] font-semibold leading-tight text-navy dark:text-white">
                  {user?.employee_name || 'Guest'}
                </p>
                <p className="font-mono text-[9.5px] font-medium uppercase tracking-[0.06em] text-emeraldBrand">
                  {user?.role_code || 'viewer'}
                </p>
              </div>
            </div>
          </div>
        </header>

        {/* Scrollable Content Canvas */}
        <main className="flex-1 overflow-y-auto px-4 py-6 lg:px-8 lg:py-7">
          <div key={location.pathname} className="guardian-enter mx-auto max-w-[1440px]">
            <Outlet />
          </div>
        </main>

        <FloatingCopilotWidget />
      </div>
    </div>
  );
};
