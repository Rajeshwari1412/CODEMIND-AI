import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import {
  apiRequest,
  getStoredToken,
  getStoredWorkspaceId,
  setStoredToken,
  setStoredWorkspaceId,
} from '../services/api';
import { User, Workspace } from '../types';

interface AuthContextValue {
  user: User | null;
  workspaces: Workspace[];
  activeWorkspace: Workspace | null;
  loading: boolean;
  setActiveWorkspaceId: (id: string) => void;
  refreshWorkspaces: () => Promise<Workspace[]>;
  login: (email: string, password: string) => Promise<void>;
  register: (name: string, email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [activeWorkspaceId, setActiveWsIdState] = useState<string | null>(getStoredWorkspaceId());
  const [loading, setLoading] = useState(true);

  const setActiveWorkspaceId = useCallback((id: string) => {
    setStoredWorkspaceId(id);
    setActiveWsIdState(id);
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

  useEffect(() => {
    const init = async () => {
      const token = getStoredToken();
      if (!token) {
        setLoading(false);
        return;
      }
      try {
        const me = await apiRequest<{ user: User; workspaces_count: number }>('/auth/me');
        setUser(me.user);
        await refreshWorkspaces();
      } catch {
        setStoredToken(null);
        setUser(null);
      } finally {
        setLoading(false);
      }
    };
    init();
  }, [refreshWorkspaces]);

  const login = async (email: string, password: string) => {
    const resp = await apiRequest<{ access_token: string; user: User }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    setStoredToken(resp.access_token);
    setUser(resp.user);
    await refreshWorkspaces();
  };

  const register = async (name: string, email: string, password: string) => {
    const resp = await apiRequest<{ access_token: string; user: User }>('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ name, email, password }),
    });
    setStoredToken(resp.access_token);
    setUser(resp.user);
    await refreshWorkspaces();
  };

  const logout = async () => {
    try {
      await apiRequest('/auth/logout', { method: 'POST' });
    } catch {
      // ignore error on logout
    }
    setStoredToken(null);
    setStoredWorkspaceId(null);
    setUser(null);
    setWorkspaces([]);
    setActiveWsIdState(null);
  };

  const activeWorkspace =
    workspaces.find((w) => w.id === activeWorkspaceId) || workspaces[0] || null;

  return (
    <AuthContext.Provider
      value={{
        user,
        workspaces,
        activeWorkspace,
        loading,
        setActiveWorkspaceId,
        refreshWorkspaces,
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
