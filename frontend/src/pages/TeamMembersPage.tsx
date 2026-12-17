import React, { useCallback, useEffect, useState } from 'react';
import { UserPlus, Users } from 'lucide-react';
import { Card, EmptyState, LoadingState, PageHeader, StatusBanner } from '../components/ui';
import { useAuth } from '../hooks/useAuth';
import { apiRequest } from '../services/api';
import { WorkspaceMember } from '../types';

export function TeamMembersPage() {
  const { user, activeWorkspace } = useAuth();
  const [members, setMembers] = useState<WorkspaceMember[]>([]);
  const [loading, setLoading] = useState(false);
  const [email, setEmail] = useState('');
  const [role, setRole] = useState<'admin' | 'reviewer' | 'developer'>('reviewer');
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState('');

  const loadMembers = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError('');
    try {
      const list = await apiRequest<WorkspaceMember[]>(
        `/workspaces/${activeWorkspace.id}/members`
      );
      setMembers(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load members');
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace]);

  useEffect(() => {
    loadMembers();
  }, [loadMembers]);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace || !email.trim()) return;
    setAdding(true);
    setError('');
    try {
      await apiRequest(`/workspaces/${activeWorkspace.id}/members`, {
        method: 'POST',
        body: JSON.stringify({ email: email.trim(), role }),
      });
      setEmail('');
      await loadMembers();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to add member');
    } finally {
      setAdding(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Profile & Team Members"
        subtitle="Manage your profile and workspace role-based access (Admin, Reviewer, Developer)"
      />

      <Card className="p-5 mb-6">
        <h2 className="text-sm font-semibold text-slate-200 mb-2">Your Account</h2>
        <div className="text-xs text-slate-300 space-y-1">
          <div>Name: {user?.name}</div>
          <div>Email: {user?.email}</div>
          <div>Active Workspace Role: {activeWorkspace?.role || 'None'}</div>
        </div>
      </Card>

      {!activeWorkspace ? (
        <EmptyState
          icon={Users}
          title="No workspace selected"
          description="Select or create a workspace to manage team members."
        />
      ) : (
        <>
          {error && (
            <div className="mb-4">
              <StatusBanner tone="error" title="Membership Error" message={error} />
            </div>
          )}

          {activeWorkspace.role === 'admin' && (
            <Card className="p-5 mb-6">
              <h2 className="text-sm font-semibold text-slate-200 mb-3">
                Add or Update Workspace Member
              </h2>
              <form onSubmit={handleAdd} className="flex flex-col sm:flex-row gap-3">
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="Registered user email..."
                  className="flex-1 bg-[#090d16] border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100"
                />
                <select
                  value={role}
                  onChange={(e) => setRole(e.target.value as 'admin' | 'reviewer' | 'developer')}
                  className="bg-[#090d16] border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100"
                >
                  <option value="developer">Developer</option>
                  <option value="reviewer">Reviewer</option>
                  <option value="admin">Admin</option>
                </select>
                <button
                  type="submit"
                  disabled={adding}
                  className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium disabled:opacity-50"
                >
                  <UserPlus className="w-4 h-4" />
                  {adding ? 'Saving...' : 'Add / Update'}
                </button>
              </form>
            </Card>
          )}

          {loading ? (
            <LoadingState />
          ) : (
            <Card className="p-5">
              <h2 className="text-sm font-semibold text-slate-200 mb-3">
                Workspace Members ({members.length})
              </h2>
              <div className="divide-y divide-slate-800/80">
                {members.map((m) => (
                  <div key={m.id} className="py-3 flex items-center justify-between text-xs">
                    <div>
                      <div className="font-medium text-slate-200">{m.user_name}</div>
                      <div className="text-slate-400">{m.user_email}</div>
                    </div>
                    <span className="px-2.5 py-1 rounded bg-slate-800 text-indigo-300 font-mono uppercase">
                      {m.role}
                    </span>
                  </div>
                ))}
              </div>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
