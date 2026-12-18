import React, { useCallback, useEffect, useState } from 'react';
import { Ban, MailPlus, RefreshCw, UserPlus, Users } from 'lucide-react';
import { Card, EmptyState, LoadingState, PageHeader, StatusBanner } from '../components/ui';
import { useAuth } from '../hooks/useAuth';
import { apiRequest } from '../services/api';
import { Invitation, SystemRole, WorkspaceMember } from '../types';

export function TeamMembersPage() {
  const { user, activeWorkspace, hasPermission } = useAuth();
  const [members, setMembers] = useState<WorkspaceMember[]>([]);
  const [invitations, setInvitations] = useState<Invitation[]>([]);
  const [loading, setLoading] = useState(false);
  const [email, setEmail] = useState('');
  const [role, setRole] = useState<'admin' | 'reviewer' | 'developer'>('reviewer');
  const [adding, setAdding] = useState(false);
  const [inviteName, setInviteName] = useState('');
  const [inviteEmail, setInviteEmail] = useState('');
  const [inviteRole, setInviteRole] = useState<SystemRole>('developer');
  const [inviting, setInviting] = useState(false);
  const [inviteBanner, setInviteBanner] = useState<{ msg: string; url?: string | null } | null>(null);
  const [error, setError] = useState('');

  const canInvite = hasPermission('invites:manage');
  const canManageUsers = hasPermission('users:manage');

  const loadMembers = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError('');
    try {
      const list = await apiRequest<WorkspaceMember[]>(
        `/workspaces/${activeWorkspace.id}/members`
      );
      setMembers(list);
      if (canInvite) {
        const invList = await apiRequest<Invitation[]>('/admin/invitations');
        setInvitations(invList);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load members');
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace, canInvite]);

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

  const handleSendInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inviteName.trim() || !inviteEmail.trim()) return;
    setInviting(true);
    setError('');
    setInviteBanner(null);
    try {
      const created = await apiRequest<Invitation>('/admin/invitations', {
        method: 'POST',
        body: JSON.stringify({
          full_name: inviteName.trim(),
          email: inviteEmail.trim(),
          role: inviteRole,
          workspace_id: activeWorkspace?.id || null,
        }),
      });
      setInviteName('');
      setInviteEmail('');
      setInviteBanner({
        msg: `Single-use invitation sent to ${created.email} (${created.role}).`,
        url: created.dev_invitation_url,
      });
      await loadMembers();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to send invitation');
    } finally {
      setInviting(false);
    }
  };

  const handleResend = async (id: string) => {
    setError('');
    setInviteBanner(null);
    try {
      const updated = await apiRequest<Invitation>(`/admin/invitations/${id}/resend`, {
        method: 'POST',
      });
      setInviteBanner({
        msg: `Invitation resent to ${updated.email}.`,
        url: updated.dev_invitation_url,
      });
      await loadMembers();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to resend invitation');
    }
  };

  const handleRevoke = async (id: string) => {
    setError('');
    try {
      await apiRequest(`/admin/invitations/${id}/revoke`, { method: 'POST' });
      await loadMembers();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to revoke invitation');
    }
  };

  return (
    <div>
      <PageHeader
        title="Profile & Team Members"
        subtitle="Manage your profile, workspace access, and single-use team invitations"
      />

      <Card className="p-5 mb-6">
        <h2 className="text-sm font-semibold text-slate-200 mb-2">Your Account</h2>
        <div className="text-xs text-slate-300 space-y-1">
          <div>Name: {user?.name}</div>
          <div>Email: {user?.email}</div>
          <div>System Role: <span className="uppercase font-mono text-indigo-300">{user?.role}</span></div>
          <div>Active Workspace Role: {activeWorkspace?.role || 'None'}</div>
        </div>
      </Card>

      {error && (
        <div className="mb-4">
          <StatusBanner tone="error" title="Team Management Error" message={error} />
        </div>
      )}

      {inviteBanner && (
        <Card className="p-4 mb-5 border-emerald-500/30 bg-emerald-500/10">
          <div className="text-xs font-medium text-emerald-300">{inviteBanner.msg}</div>
          {inviteBanner.url && (
            <div className="mt-2 text-xs">
              <span className="text-slate-400">Local Dev Outbox Invitation Link: </span>
              <a
                href={inviteBanner.url}
                className="text-indigo-300 underline break-all"
              >
                {inviteBanner.url}
              </a>
            </div>
          )}
        </Card>
      )}

      {canInvite && (
        <Card className="p-5 mb-6">
          <h2 className="text-sm font-semibold text-slate-200 mb-3 flex items-center gap-2">
            <MailPlus className="w-4 h-4 text-indigo-400" />
            Invite New Team Member (Single-Use Email Link)
          </h2>
          <form onSubmit={handleSendInvite} className="grid grid-cols-1 md:grid-cols-4 gap-3">
            <input
              type="text"
              required
              minLength={2}
              value={inviteName}
              onChange={(e) => setInviteName(e.target.value)}
              placeholder="Full Name (e.g. Rajeshwari Kotoju)"
              className="bg-[#090d16] border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100"
            />
            <input
              type="email"
              required
              value={inviteEmail}
              onChange={(e) => setInviteEmail(e.target.value)}
              placeholder="Email address"
              className="bg-[#090d16] border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100"
            />
            <select
              value={inviteRole}
              onChange={(e) => setInviteRole(e.target.value as SystemRole)}
              className="bg-[#090d16] border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100"
            >
              <option value="developer">Developer (Team Member)</option>
              <option value="team_lead">Team Lead</option>
              <option value="viewer">Viewer</option>
              <option value="admin">Admin</option>
            </select>
            <button
              type="submit"
              disabled={inviting}
              className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium disabled:opacity-50"
            >
              <MailPlus className="w-4 h-4" />
              {inviting ? 'Sending...' : 'Send Invitation'}
            </button>
          </form>

          {invitations.length > 0 && (
            <div className="mt-5 pt-4 border-t border-slate-800">
              <div className="text-xs font-semibold text-slate-300 mb-2">
                Invitations ({invitations.length})
              </div>
              <div className="divide-y divide-slate-800/80">
                {invitations.map((inv) => (
                  <div key={inv.id} className="py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs">
                    <div>
                      <span className="font-medium text-slate-200">{inv.full_name}</span>{' '}
                      <span className="text-slate-400">({inv.email})</span>
                      <span className="ml-2 px-2 py-0.5 rounded bg-slate-800 text-indigo-300 font-mono uppercase text-[10px]">
                        {inv.role}
                      </span>
                      <span className="ml-2 px-2 py-0.5 rounded bg-slate-800 text-slate-300 font-mono uppercase text-[10px]">
                        {inv.status}
                      </span>
                    </div>
                    {inv.status !== 'accepted' && (
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => handleResend(inv.id)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200"
                        >
                          <RefreshCw className="w-3 h-3" /> Resend
                        </button>
                        {inv.status === 'pending' && (
                          <button
                            type="button"
                            onClick={() => handleRevoke(inv.id)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-rose-500/15 hover:bg-rose-500/25 text-rose-300"
                          >
                            <Ban className="w-3 h-3" /> Revoke
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </Card>
      )}

      {!activeWorkspace ? (
        <EmptyState
          icon={Users}
          title="No workspace selected"
          description="Select or create a workspace to manage team members."
        />
      ) : (
        <>
          {canManageUsers && (
            <Card className="p-5 mb-6">
              <h2 className="text-sm font-semibold text-slate-200 mb-3">
                Add Existing Registered User to Workspace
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
                  <option value="reviewer">Reviewer / Team Lead</option>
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
