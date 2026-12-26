import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { I18nProvider } from './i18n';
import { EnterpriseLayout } from './layouts/EnterpriseLayout';
import { AgentHistoryPage } from './pages/AgentHistoryPage';
import { ApprovalsPage } from './pages/ApprovalsPage';
import { AssetsPage } from './pages/AssetsPage';
import { AuditLogPage } from './pages/AuditLogPage';
import { ChatbotPage } from './pages/ChatbotPage';
import { DashboardPage } from './pages/DashboardPage';
import { HelpdeskPage } from './pages/HelpdeskPage';
import { ItOpsCenterPage } from './pages/ItOpsCenterPage';
import { KnowledgeBasePage } from './pages/KnowledgeBasePage';
import { LoginPage } from './pages/LoginPage';
import { OrchestratorPage } from './pages/OrchestratorPage';
import { QrScannerPage } from './pages/QrScannerPage';
import { ReportsPage } from './pages/ReportsPage';
import { RolesPage } from './pages/RolesPage';
import { SecurityCenterPage } from './pages/SecurityCenterPage';
import { SettingsPage } from './pages/SettingsPage';
import { UsersPage } from './pages/UsersPage';
import { VulnerabilitiesPage } from './pages/VulnerabilitiesPage';
import { AuthProvider, useAuth } from './stores/AuthContext';
import { ThemeProvider } from './stores/ThemeContext';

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
  return <EnterpriseLayout />;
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
