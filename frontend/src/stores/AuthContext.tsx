import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api, setCsrfToken } from '../services/api';
import type { UserProfile } from '../types';

interface AuthContextValue {
  user: UserProfile | null;
  loadingSession: boolean;
  backendConnected: boolean;
  pendingApprovalCount: number;
  refreshPendingCount: () => Promise<void>;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  loadingSession: true,
  backendConnected: false,
  pendingApprovalCount: 0,
  refreshPendingCount: async () => undefined,
  login: async () => undefined,
  logout: async () => undefined,
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loadingSession, setLoadingSession] = useState(true);
  const [backendConnected, setBackendConnected] = useState(false);
  const [pendingApprovalCount, setPendingApprovalCount] = useState(0);

  const refreshPendingCount = useCallback(async () => {
    try {
      const summary = await api.dashboardSummary();
      setPendingApprovalCount(summary.pending_approvals);
    } catch {
      // ignore if user lacks permission
    }
  }, []);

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

  const login = async (email: string, password: string) => {
    const profile = await api.login(email, password);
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
    setCsrfToken('');
    setUser(null);
    setBackendConnected(false);
    setPendingApprovalCount(0);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loadingSession,
        backendConnected,
        pendingApprovalCount,
        refreshPendingCount,
        login,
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
