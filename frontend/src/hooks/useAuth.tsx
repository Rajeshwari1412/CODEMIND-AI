import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import {
  apiRequest,
  getStoredWorkspaceId,
  setStoredWorkspaceId,
} from '../services/api';
import { RegisterResult, SetupStatus, User, Workspace } from '../types';

interface AuthContextValue {
  user: User | null;
  permissions: string[];
  setupStatus: SetupStatus | null;
  workspaces: Workspace[];
  activeWorkspace: Workspace | null;
  loading: boolean;
  hasPermission: (perm: string) => boolean;
  setActiveWorkspaceId: (id: string) => void;
  refreshSetupStatus: () => Promise<SetupStatus | null>;
  refreshSession: () => Promise<void>;
  refreshWorkspaces: () => Promise<Workspace[]>;
  setupAdmin: (name: string, email: string, password: string, confirmPassword: string) => Promise<void>;
  login: (email: string, password: string) => Promise<void>;
  register: (name: string, email: string, password: string, confirmPassword: string) => Promise<RegisterResult>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [permissions, setPermissions] = useState<string[]>([]);
  const [setupStatus, setSetupStatus] = useState<SetupStatus | null>(null);
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [activeWorkspaceId, setActiveWsIdState] = useState<string | null>(getStoredWorkspaceId());
  const [loading, setLoading] = useState(true);

  const setActiveWorkspaceId = useCallback((id: string) => {
    setStoredWorkspaceId(id);
    setActiveWsIdState(id);
  }, []);

  const refreshSetupStatus = useCallback(async (): Promise<SetupStatus | null> => {
    try {
      const st = await apiRequest<SetupStatus>('/auth/setup-status');
      setSetupStatus(st);
      return st;
    } catch {
      return null;
    }
  }, []);

  const refreshWorkspaces = useCallback(async (): Promise<Workspace[]> => {
    const list = await apiRequest<Workspace[]>('/workspaces');
    setWorkspaces(list);
    if (list.length > 0) {
      const saved = getStoredWorkspaceId();
      const found = list.find((w) => w.id === saved);
      const nextId = found ? found.id : list[0].id;
      setStoredWorkspaceId(nextId);
      setActiveWsIdState(nextId);
    } else {
      setStoredWorkspaceId(null);
      setActiveWsIdState(null);
    }
    return list;
  }, []);

  const refreshSession = useCallback(async () => {
    try {
      const me = await apiRequest<{ user: User; workspaces_count: number; permissions?: string[] }>('/auth/me');
      setUser(me.user);
      setPermissions(me.permissions || []);
      await refreshWorkspaces();
    } catch {
      setUser(null);
      setPermissions([]);
      setWorkspaces([]);
    }
  }, [refreshWorkspaces]);

  useEffect(() => {
    const init = async () => {
      await Promise.all([refreshSetupStatus(), refreshSession()]);
      setLoading(false);
    };
    init();
  }, [refreshSetupStatus, refreshSession]);

  const hasPermission = useCallback(
    (perm: string) => user?.role === 'admin' || permissions.includes(perm),
    [user, permissions]
  );

  const setupAdmin = async (
    name: string,
    email: string,
    password: string,
    confirmPassword: string
  ) => {
    const resp = await apiRequest<{ user: User }>('/auth/setup-admin', {
      method: 'POST',
      body: JSON.stringify({
        name,
        email,
        password,
        confirm_password: confirmPassword,
      }),
    });
    setUser(resp.user);
    await Promise.all([refreshSetupStatus(), refreshSession()]);
  };

  const login = async (email: string, password: string) => {
    const resp = await apiRequest<{ user: User }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    setUser(resp.user);
    await refreshSession();
  };

  const register = async (
    name: string,
    email: string,
    password: string,
    confirmPassword: string
  ): Promise<RegisterResult> => {
    return apiRequest<RegisterResult>('/auth/register', {
      method: 'POST',
      body: JSON.stringify({
        name,
        email,
        password,
        confirm_password: confirmPassword,
      }),
    });
  };

  const logout = async () => {
    try {
      await apiRequest('/auth/logout', { method: 'POST' });
    } catch {
      // ignore error on logout
    }
    setStoredWorkspaceId(null);
    setUser(null);
    setPermissions([]);
    setWorkspaces([]);
    setActiveWsIdState(null);
  };

  const activeWorkspace =
    workspaces.find((w) => w.id === activeWorkspaceId) || workspaces[0] || null;

  return (
    <AuthContext.Provider
      value={{
        user,
        permissions,
        setupStatus,
        workspaces,
        activeWorkspace,
        loading,
        hasPermission,
        setActiveWorkspaceId,
        refreshSetupStatus,
        refreshSession,
        refreshWorkspaces,
        setupAdmin,
        login,
        register,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used inside AuthProvider');
  }
  return ctx;
}
