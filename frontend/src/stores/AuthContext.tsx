import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api, setCsrfToken, setUnauthorizedHandler, type LoginOutcome } from '../services/api';
import type { UserProfile } from '../types';

interface AuthContextValue {
  user: UserProfile | null;
  loadingSession: boolean;
  backendConnected: boolean;
  pendingApprovalCount: number;
  openTicketCount: number;
  refreshPendingCount: () => Promise<void>;
  syncCounts: (pendingApprovals: number, openTickets: number) => void;
  login: (email: string, password: string) => Promise<LoginOutcome>;
  loginMfa: (challengeToken: string, code: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  loadingSession: true,
  backendConnected: false,
  pendingApprovalCount: 0,
  openTicketCount: 0,
  refreshPendingCount: async () => undefined,
  syncCounts: () => undefined,
  login: async () => ({ user: null, mfaRequired: false, mfaChallengeToken: null }),
  loginMfa: async () => undefined,
  logout: async () => undefined,
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loadingSession, setLoadingSession] = useState(true);
  const [backendConnected, setBackendConnected] = useState(false);
  const [pendingApprovalCount, setPendingApprovalCount] = useState(0);
  const [openTicketCount, setOpenTicketCount] = useState(0);

  const clearSessionState = useCallback(() => {
    setCsrfToken('');
    setUser(null);
    setBackendConnected(false);
    setPendingApprovalCount(0);
    setOpenTicketCount(0);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(clearSessionState);
    return () => setUnauthorizedHandler(null);
  }, [clearSessionState]);

  const syncCounts = useCallback((pendingApprovals: number, openTickets: number) => {
    setPendingApprovalCount(pendingApprovals);
    setOpenTicketCount(openTickets);
  }, []);

  const refreshPendingCount = useCallback(async () => {
    try {
      const summary = await api.dashboardSummary();
      syncCounts(summary.pending_approvals, summary.open_tickets);
    } catch {
      // ignore if user lacks permission
    }
  }, [syncCounts]);

  useEffect(() => {
    let active = true;
    api
      .me()
      .then((profile) => {
        if (!active) return;
        setUser(profile);
        setBackendConnected(true);
        void refreshPendingCount();
      })
      .catch(() => {
        if (!active) return;
        setUser(null);
        setBackendConnected(false);
      })
      .finally(() => {
        if (active) setLoadingSession(false);
      });
    return () => {
      active = false;
    };
  }, [refreshPendingCount]);

  const login = async (email: string, password: string): Promise<LoginOutcome> => {
    const outcome = await api.login(email, password);
    if (!outcome.mfaRequired && outcome.user) {
      setUser(outcome.user);
      setBackendConnected(true);
      await refreshPendingCount();
    }
    return outcome;
  };

  const loginMfa = async (challengeToken: string, code: string) => {
    const profile = await api.loginMfa(challengeToken, code);
    setUser(profile);
    setBackendConnected(true);
    await refreshPendingCount();
  };

  const logout = async () => {
    if (backendConnected) {
      try {
        await api.logout();
      } catch {
        // clear local state regardless
      }
    }
    clearSessionState();
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loadingSession,
        backendConnected,
        pendingApprovalCount,
        openTicketCount,
        refreshPendingCount,
        syncCounts,
        login,
        loginMfa,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
