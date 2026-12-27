import React, { Suspense, lazy } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { I18nProvider } from './i18n';
import { EnterpriseLayout } from './layouts/EnterpriseLayout';
import { LoginPage } from './pages/LoginPage';
import { AuthProvider, useAuth } from './stores/AuthContext';
import { ThemeProvider } from './stores/ThemeContext';

const AgentHistoryPage = lazy(() => import('./pages/AgentHistoryPage').then((m) => ({ default: m.AgentHistoryPage })));
const ApprovalsPage = lazy(() => import('./pages/ApprovalsPage').then((m) => ({ default: m.ApprovalsPage })));
const AssetsPage = lazy(() => import('./pages/AssetsPage').then((m) => ({ default: m.AssetsPage })));
const AuditLogPage = lazy(() => import('./pages/AuditLogPage').then((m) => ({ default: m.AuditLogPage })));
const ChatbotPage = lazy(() => import('./pages/ChatbotPage').then((m) => ({ default: m.ChatbotPage })));
const DashboardPage = lazy(() => import('./pages/DashboardPage').then((m) => ({ default: m.DashboardPage })));
const HelpdeskPage = lazy(() => import('./pages/HelpdeskPage').then((m) => ({ default: m.HelpdeskPage })));
const ItOpsCenterPage = lazy(() => import('./pages/ItOpsCenterPage').then((m) => ({ default: m.ItOpsCenterPage })));
const KnowledgeBasePage = lazy(() => import('./pages/KnowledgeBasePage').then((m) => ({ default: m.KnowledgeBasePage })));
const OrchestratorPage = lazy(() => import('./pages/OrchestratorPage').then((m) => ({ default: m.OrchestratorPage })));
const QrScannerPage = lazy(() => import('./pages/QrScannerPage').then((m) => ({ default: m.QrScannerPage })));
const ReportsPage = lazy(() => import('./pages/ReportsPage').then((m) => ({ default: m.ReportsPage })));
const RolesPage = lazy(() => import('./pages/RolesPage').then((m) => ({ default: m.RolesPage })));
const SecurityCenterPage = lazy(() => import('./pages/SecurityCenterPage').then((m) => ({ default: m.SecurityCenterPage })));
const SettingsPage = lazy(() => import('./pages/SettingsPage').then((m) => ({ default: m.SettingsPage })));
const UsersPage = lazy(() => import('./pages/UsersPage').then((m) => ({ default: m.UsersPage })));
const VulnerabilitiesPage = lazy(() => import('./pages/VulnerabilitiesPage').then((m) => ({ default: m.VulnerabilitiesPage })));

const PageFallback = () => (
  <div className="flex min-h-[240px] items-center justify-center text-sm text-slate-500 dark:text-slate-400">
    กำลังโหลดหน้าจอ...
  </div>
);

function ProtectedShell() {
  const { user, loadingSession } = useAuth();
  if (loadingSession) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-bgLight text-sm text-navy dark:bg-navy-dark dark:text-slate-200">
        กำลังตรวจสอบสิทธิ์การใช้งาน...
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return (
    <Suspense fallback={<PageFallback />}>
      <EnterpriseLayout />
    </Suspense>
  );
}

export const App: React.FC = () => (
  <ThemeProvider>
    <I18nProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route element={<ProtectedShell />}>
              <Route path="/dashboard" element={<DashboardPage />} />
              <Route path="/chat" element={<ChatbotPage />} />
              <Route path="/orchestrator" element={<OrchestratorPage />} />
              <Route path="/it-ops" element={<ItOpsCenterPage />} />
              <Route path="/helpdesk" element={<HelpdeskPage />} />
              <Route path="/assets" element={<AssetsPage />} />
              <Route path="/qr-scanner" element={<QrScannerPage />} />
              <Route path="/security" element={<SecurityCenterPage />} />
              <Route path="/security/vulnerabilities" element={<VulnerabilitiesPage />} />
              <Route path="/knowledge-base" element={<KnowledgeBasePage />} />
              <Route path="/approvals" element={<ApprovalsPage />} />
              <Route path="/agents/history" element={<AgentHistoryPage />} />
              <Route path="/reports" element={<ReportsPage />} />
              <Route path="/admin/users" element={<UsersPage />} />
              <Route path="/admin/roles" element={<RolesPage />} />
              <Route path="/admin/audit-logs" element={<AuditLogPage />} />
              <Route path="/admin/settings" element={<SettingsPage />} />
            </Route>
            <Route path="*" element={<Navigate to="/login" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </I18nProvider>
  </ThemeProvider>
);

export default App;
