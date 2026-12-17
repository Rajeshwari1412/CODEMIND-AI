import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  Ban,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Copy,
  Edit3,
  Globe,
  Loader2,
  Mail,
  RefreshCw,
  Search,
  Shield,
  UserCheck,
  UserPlus,
  UserX,
  X,
} from 'lucide-react';
import { Card, LoadingState, PageHeader, StatusBanner } from '../components/ui';
import { useAuth } from '../hooks/useAuth';
import { apiRequest } from '../services/api';
import type {
  AdminUser,
  AdminUserActivity,
  AdminUsersPage as AdminUsersPageData,
  Invitation,
  RegistrationSettings,
  SystemRole,
} from '../types';

const ROLE_LABELS: Record<SystemRole, string> = {
  admin: 'Admin',
  team_lead: 'Team Lead',
  developer: 'Developer',
  viewer: 'Viewer',
};

const ROLE_BADGE_STYLES: Record<SystemRole, string> = {
  admin: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
  team_lead: 'bg-violet-500/15 text-violet-300 border-violet-500/30',
  developer: 'bg-indigo-500/15 text-indigo-300 border-indigo-500/30',
  viewer: 'bg-slate-700/60 text-slate-300 border-slate-600/60',
};

const INVITE_STATUS_STYLES: Record<string, string> = {
  pending: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  accepted: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  revoked: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
  expired: 'bg-slate-700/60 text-slate-400 border-slate-600/60',
};

function formatDate(iso?: string | null): string {
  if (!iso) return 'Never';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export default function AdminUsersPage() {
  const { user: currentUser, workspaces, activeWorkspace } = useAuth();

  // Users directory state
  const [usersData, setUsersData] = useState<AdminUsersPageData | null>(null);
  const [loadingUsers, setLoadingUsers] = useState(true);
  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState<string>('all');
  const [activeFilter, setActiveFilter] = useState<string>('all');
  const [verifiedFilter, setVerifiedFilter] = useState<string>('all');
  const [page, setPage] = useState(1);
  const pageSize = 10;

  // Registration settings & invitations state
  const [regSettings, setRegSettings] = useState<RegistrationSettings | null>(null);
  const [togglingReg, setTogglingReg] = useState(false);
  const [invitations, setInvitations] = useState<Invitation[]>([]);
  const [loadingInvites, setLoadingInvites] = useState(true);

  // Page feedback banners
  const [banner, setBanner] = useState<{
    tone: 'success' | 'error' | 'info' | 'warning';
    title: string;
    message: string;
    devUrl?: string | null;
  } | null>(null);

  // Invite modal
  const [showInviteModal, setShowInviteModal] = useState(false);
  const [inviteName, setInviteName] = useState('');
  const [inviteEmail, setInviteEmail] = useState('');
  const [inviteRole, setInviteRole] = useState<SystemRole>('developer');
  const [inviteWorkspaceId, setInviteWorkspaceId] = useState<string>('');
  const [inviting, setInviting] = useState(false);
  const [inviteError, setInviteError] = useState<string | null>(null);

  // Edit user modal
  const [editingUser, setEditingUser] = useState<AdminUser | null>(null);
  const [editName, setEditName] = useState('');
  const [editRole, setEditRole] = useState<SystemRole>('developer');
  const [savingEdit, setSavingEdit] = useState(false);
  const [editError, setEditError] = useState<string | null>(null);

  // Activity modal
  const [activityUser, setActivityUser] = useState<AdminUser | null>(null);
  const [activityData, setActivityData] = useState<AdminUserActivity | null>(null);
  const [loadingActivity, setLoadingActivity] = useState(false);

  // Confirmation dialog state
  const [confirmState, setConfirmState] = useState<{
    title: string;
    message: string;
    confirmLabel: string;
    destructive?: boolean;
    onConfirm: () => Promise<void>;
  } | null>(null);
  const [confirmBusy, setConfirmBusy] = useState(false);

  // Debounce search input
  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedSearch(search.trim());
      setPage(1);
    }, 250);
    return () => clearTimeout(t);
  }, [search]);

  useEffect(() => {
    if (activeWorkspace && !inviteWorkspaceId) {
      setInviteWorkspaceId(activeWorkspace.id);
    }
  }, [activeWorkspace, inviteWorkspaceId]);

  const loadUsers = useCallback(async () => {
    setLoadingUsers(true);
    try {
      const params = new URLSearchParams({
        page: String(page),
        page_size: String(pageSize),
      });
      if (debouncedSearch) params.set('search', debouncedSearch);
      if (roleFilter !== 'all') params.set('role', roleFilter);
      if (activeFilter !== 'all') params.set('active', activeFilter);
      if (verifiedFilter !== 'all') params.set('verified', verifiedFilter);

      const data = await apiRequest<AdminUsersPageData>(`/admin/users?${params.toString()}`);
      setUsersData(data);
    } catch (err) {
      setBanner({
        tone: 'error',
        title: 'Failed to load users',
        message: err instanceof Error ? err.message : 'Unable to fetch user directory.',
      });
    } finally {
      setLoadingUsers(false);
    }
  }, [page, debouncedSearch, roleFilter, activeFilter, verifiedFilter]);

  const loadSettingsAndInvites = useCallback(async () => {
    setLoadingInvites(true);
    try {
      const [settingsRes, invitesRes] = await Promise.all([
        apiRequest<RegistrationSettings>('/admin/settings/registration'),
        apiRequest<Invitation[]>('/admin/invitations'),
      ]);
      setRegSettings(settingsRes);
      setInvitations(invitesRes);
    } catch (err) {
      setBanner({
        tone: 'error',
        title: 'Failed to load admin configuration',
        message: err instanceof Error ? err.message : 'Unable to load settings or invitations.',
      });
    } finally {
      setLoadingInvites(false);
    }
  }, []);

  useEffect(() => {
    void loadUsers();
  }, [loadUsers]);

  useEffect(() => {
    void loadSettingsAndInvites();
  }, [loadSettingsAndInvites]);

  const handleTogglePublicRegistration = async () => {
    if (!regSettings) return;
    const nextValue = !regSettings.allow_public_registration;
    setConfirmState({
      title: nextValue ? 'Enable Public Registration?' : 'Disable Public Registration?',
      message: nextValue
        ? 'Anyone will be able to register a verified Developer account from the Sign Up page. Invited-only restrictions will be relaxed.'
        : 'Only users with a single-use Admin invitation link will be able to register new accounts.',
      confirmLabel: nextValue ? 'Enable Public Sign-Up' : 'Disable Public Sign-Up',
      destructive: !nextValue,
      onConfirm: async () => {
        setTogglingReg(true);
        try {
          const updated = await apiRequest<RegistrationSettings>('/admin/settings/registration', {
            method: 'PATCH',
            body: JSON.stringify({ allow_public_registration: nextValue }),
          });
          setRegSettings(updated);
          setBanner({
            tone: 'success',
            title: 'Registration setting updated',
            message: updated.allow_public_registration
              ? 'Public self-registration is now enabled (new users default to Developer and must verify email).'
              : 'Public self-registration is now disabled (invite-only mode).',
          });
        } finally {
          setTogglingReg(false);
        }
      },
    });
  };

  const openEditModal = (u: AdminUser) => {
    setEditingUser(u);
    setEditName(u.name);
    setEditRole(u.role);
    setEditError(null);
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingUser) return;
    if (editName.trim().length < 2) {
      setEditError('Full name must be at least 2 characters.');
      return;
    }
    setSavingEdit(true);
    setEditError(null);
    try {
      await apiRequest<AdminUser>(`/admin/users/${editingUser.id}`, {
        method: 'PATCH',
        body: JSON.stringify({
          name: editName.trim(),
          role: editRole,
          workspace_id: activeWorkspace?.id || undefined,
        }),
      });
      setBanner({
        tone: 'success',
        title: 'User updated',
        message: `${editName.trim()} now has role ${ROLE_LABELS[editRole]}.`,
      });
      setEditingUser(null);
      await loadUsers();
    } catch (err) {
      setEditError(err instanceof Error ? err.message : 'Unable to update user.');
    } finally {
      setSavingEdit(false);
    }
  };

  const handleToggleActive = (u: AdminUser) => {
    const nextActive = !u.is_active;
    setConfirmState({
      title: nextActive ? `Activate ${u.name}?` : `Deactivate ${u.name}?`,
      message: nextActive
        ? `${u.email} will regain access to sign in with their assigned role (${ROLE_LABELS[u.role]}).`
        : `${u.email} will immediately lose all active sessions and will not be able to sign in until reactivated.`,
      confirmLabel: nextActive ? 'Activate Account' : 'Deactivate Account',
      destructive: !nextActive,
      onConfirm: async () => {
        await apiRequest<AdminUser>(`/admin/users/${u.id}`, {
          method: 'PATCH',
          body: JSON.stringify({ is_active: nextActive }),
        });
        setBanner({
          tone: 'success',
          title: nextActive ? 'Account activated' : 'Account deactivated',
          message: `${u.name} (${u.email}) is now ${nextActive ? 'active' : 'deactivated'}.`,
        });
        await loadUsers();
      },
    });
  };

  const handleResendVerification = async (u: AdminUser) => {
    try {
      const res = await apiRequest<{ message: string; dev_verification_url?: string | null }>(
        `/admin/users/${u.id}/resend-verification`,
        { method: 'POST' }
      );
      setBanner({
        tone: 'success',
        title: 'Verification email dispatched',
        message: res.message,
        devUrl: res.dev_verification_url,
      });
    } catch (err) {
      setBanner({
        tone: 'error',
        title: 'Resend verification failed',
        message: err instanceof Error ? err.message : 'Unable to send verification link.',
      });
    }
  };

  const handleOpenActivity = async (u: AdminUser) => {
    setActivityUser(u);
    setActivityData(null);
    setLoadingActivity(true);
    try {
      const data = await apiRequest<AdminUserActivity>(`/admin/users/${u.id}/activity`);
      setActivityData(data);
    } catch (err) {
      setBanner({
        tone: 'error',
        title: 'Failed to load user activity',
        message: err instanceof Error ? err.message : 'Could not fetch audit logs and sessions.',
      });
      setActivityUser(null);
    } finally {
      setLoadingActivity(false);
    }
  };

  const handleCreateInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    if (inviteName.trim().length < 2) {
      setInviteError('Please enter a full name (at least 2 characters).');
      return;
    }
    if (!inviteEmail.trim()) {
      setInviteError('Please enter an email address.');
      return;
    }
    setInviting(true);
    setInviteError(null);
    try {
      const created = await apiRequest<Invitation>('/admin/invitations', {
        method: 'POST',
        body: JSON.stringify({
          full_name: inviteName.trim(),
          email: inviteEmail.trim(),
          role: inviteRole,
          workspace_id: inviteWorkspaceId || null,
        }),
      });
      setShowInviteModal(false);
      setInviteName('');
      setInviteEmail('');
      setInviteRole('developer');
      setBanner({
        tone: 'success',
        title: 'Invitation sent',
        message: `Single-use invitation generated for ${created.full_name} (${created.email}) as ${ROLE_LABELS[created.role]}.`,
        devUrl: created.dev_invitation_url,
      });
      await loadSettingsAndInvites();
    } catch (err) {
      setInviteError(err instanceof Error ? err.message : 'Failed to create invitation.');
    } finally {
      setInviting(false);
    }
  };

  const handleResendInvite = async (inv: Invitation) => {
    try {
      const updated = await apiRequest<Invitation>(`/admin/invitations/${inv.id}/resend`, {
        method: 'POST',
      });
      setBanner({
        tone: 'success',
        title: 'Invitation refreshed',
        message: `A fresh single-use link was issued for ${updated.email}.`,
        devUrl: updated.dev_invitation_url,
      });
      await loadSettingsAndInvites();
    } catch (err) {
      setBanner({
        tone: 'error',
        title: 'Resend failed',
        message: err instanceof Error ? err.message : 'Could not resend invitation.',
      });
    }
  };

  const handleRevokeInvite = (inv: Invitation) => {
    setConfirmState({
      title: 'Revoke Pending Invitation?',
      message: `The invitation link sent to ${inv.email} will stop working immediately.`,
      confirmLabel: 'Revoke Invitation',
      destructive: true,
      onConfirm: async () => {
        await apiRequest<Invitation>(`/admin/invitations/${inv.id}/revoke`, {
          method: 'POST',
        });
        setBanner({
          tone: 'info',
          title: 'Invitation revoked',
          message: `Invitation for ${inv.email} has been revoked.`,
        });
        await loadSettingsAndInvites();
      },
    });
  };

  const copyText = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      // Clipboard may be unavailable in restricted contexts; link remains selectable in UI.
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="User Management & Access Control"
        subtitle="Manage CodeMind AI accounts, role permissions, email verification, and registration policies."
        actions={
          <button
            type="button"
            onClick={() => {
              setInviteError(null);
              setShowInviteModal(true);
            }}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition-colors"
          >
            <UserPlus className="w-4 h-4" />
            Invite User
          </button>
        }
      />

      {banner && (
        <div className="space-y-2">
          <StatusBanner tone={banner.tone} title={banner.title} message={banner.message} />
          {banner.devUrl && (
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 px-4 py-2.5 rounded-lg bg-[#0f1623] border border-indigo-500/30 text-xs text-slate-300">
              <div className="truncate">
                <span className="text-indigo-300 font-medium mr-2">Dev Outbox Link:</span>
                <a
                  href={banner.devUrl}
                  className="text-indigo-300 underline break-all"
                  target="_blank"
                  rel="noreferrer"
                >
                  {banner.devUrl}
                </a>
              </div>
              <button
                type="button"
                onClick={() => void copyText(banner.devUrl!)}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 shrink-0"
              >
                <Copy className="w-3.5 h-3.5" />
                Copy Link
              </button>
            </div>
          )}
        </div>
      )}

      {/* Registration Settings Card */}
      <Card className="p-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="p-2.5 rounded-lg bg-indigo-500/15 border border-indigo-500/30 text-indigo-300">
              <Globe className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-slate-100">Public Registration Policy</h2>
              <p className="text-sm text-slate-400 mt-0.5">
                {regSettings?.allow_public_registration
                  ? 'Enabled: Users can self-register as Developer (email verification required, never granted Admin).'
                  : 'Disabled: Invite-only mode. Only users with a single-use Admin invitation can register.'}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-3 shrink-0">
            <span
              className={`px-2.5 py-1 rounded-full text-xs font-medium border ${
                regSettings?.allow_public_registration
                  ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                  : 'bg-slate-800 text-slate-300 border-slate-700'
              }`}
            >
              {regSettings?.allow_public_registration ? 'Public Sign-Up ON' : 'Invite-Only'}
            </span>
            <button
              type="button"
              disabled={!regSettings || togglingReg}
              onClick={() => void handleTogglePublicRegistration()}
              className="px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-sm text-slate-200 font-medium disabled:opacity-50 transition-colors"
            >
              {togglingReg
                ? 'Updating...'
                : regSettings?.allow_public_registration
                ? 'Disable Public Registration'
                : 'Enable Public Registration'}
            </button>
          </div>
        </div>
      </Card>

      {/* Users Directory */}
      <Card className="p-5 space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          <div className="relative flex-1 max-w-md">
            <Search className="w-4 h-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by full name or email..."
              className="w-full pl-9 pr-3 py-2 rounded-lg bg-[#090d16] border border-slate-800 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-indigo-500"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <select
              aria-label="Filter by role"
              value={roleFilter}
              onChange={(e) => {
                setRoleFilter(e.target.value);
                setPage(1);
              }}
              className="px-3 py-2 rounded-lg bg-[#090d16] border border-slate-800 text-xs text-slate-200 focus:outline-none focus:border-indigo-500"
            >
              <option value="all">All Roles</option>
              <option value="admin">Admin</option>
              <option value="team_lead">Team Lead</option>
              <option value="developer">Developer</option>
              <option value="viewer">Viewer</option>
            </select>

            <select
              aria-label="Filter by status"
              value={activeFilter}
              onChange={(e) => {
                setActiveFilter(e.target.value);
                setPage(1);
              }}
              className="px-3 py-2 rounded-lg bg-[#090d16] border border-slate-800 text-xs text-slate-200 focus:outline-none focus:border-indigo-500"
            >
              <option value="all">All Account Status</option>
              <option value="true">Active Only</option>
              <option value="false">Deactivated Only</option>
            </select>

            <select
              aria-label="Filter by verification"
              value={verifiedFilter}
              onChange={(e) => {
                setVerifiedFilter(e.target.value);
                setPage(1);
              }}
              className="px-3 py-2 rounded-lg bg-[#090d16] border border-slate-800 text-xs text-slate-200 focus:outline-none focus:border-indigo-500"
            >
              <option value="all">All Verification</option>
              <option value="true">Verified Only</option>
              <option value="false">Pending Verification</option>
            </select>

            <button
              type="button"
              onClick={() => void loadUsers()}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-200 border border-slate-700"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              Refresh
            </button>
          </div>
        </div>

        {loadingUsers ? (
          <LoadingState label="Loading user directory..." />
        ) : !usersData || usersData.items.length === 0 ? (
          <div className="py-12 text-center text-sm text-slate-400">
            No users match your current search or filter criteria.
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-sm">
                <thead>
                  <tr className="border-b border-slate-800 text-xs uppercase tracking-wider text-slate-400">
                    <th className="py-3 pr-4">User</th>
                    <th className="py-3 px-3">Role</th>
                    <th className="py-3 px-3">Account</th>
                    <th className="py-3 px-3">Email Verification</th>
                    <th className="py-3 px-3">Registered</th>
                    <th className="py-3 px-3">Last Login</th>
                    <th className="py-3 pl-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {usersData.items.map((u) => {
                    const isSelf = currentUser?.id === u.id;
                    return (
                      <tr key={u.id} className="hover:bg-slate-900/40">
                        <td className="py-3.5 pr-4">
                          <div className="font-medium text-slate-100 flex items-center gap-2">
                            {u.name}
                            {isSelf && (
                              <span className="text-[11px] px-1.5 py-0.5 rounded bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
                                You
                              </span>
                            )}
                          </div>
                          <div className="text-xs text-slate-400 mt-0.5">{u.email}</div>
                        </td>
                        <td className="py-3.5 px-3">
                          <span
                            className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium border ${
                              ROLE_BADGE_STYLES[u.role] || ROLE_BADGE_STYLES.developer
                            }`}
                          >
                            <Shield className="w-3 h-3" />
                            {ROLE_LABELS[u.role] || u.role}
                          </span>
                        </td>
                        <td className="py-3.5 px-3">
                          <span
                            className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium border ${
                              u.is_active
                                ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                                : 'bg-rose-500/15 text-rose-300 border-rose-500/30'
                            }`}
                          >
                            {u.is_active ? 'Active' : 'Deactivated'}
                          </span>
                        </td>
                        <td className="py-3.5 px-3">
                          {u.is_verified ? (
                            <span className="inline-flex items-center gap-1 text-xs text-emerald-300">
                              <CheckCircle2 className="w-3.5 h-3.5" />
                              Verified
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1 text-xs text-amber-300">
                              <Mail className="w-3.5 h-3.5" />
                              Pending
                            </span>
                          )}
                        </td>
                        <td className="py-3.5 px-3 text-xs text-slate-400 whitespace-nowrap">
                          {formatDate(u.created_at)}
                        </td>
                        <td className="py-3.5 px-3 text-xs text-slate-400 whitespace-nowrap">
                          {formatDate(u.last_login_at)}
                        </td>
                        <td className="py-3.5 pl-3">
                          <div className="flex items-center justify-end gap-1.5 flex-wrap">
                            <button
                              type="button"
                              onClick={() => openEditModal(u)}
                              title="Edit details and role"
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-xs text-slate-200 border border-slate-700"
                            >
                              <Edit3 className="w-3.5 h-3.5" />
                              Edit
                            </button>

                            {!u.is_verified && (
                              <button
                                type="button"
                                onClick={() => void handleResendVerification(u)}
                                title="Resend verification email"
                                className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-amber-500/15 hover:bg-amber-500/25 text-xs text-amber-200 border border-amber-500/30"
                              >
                                <Mail className="w-3.5 h-3.5" />
                                Verify Link
                              </button>
                            )}

                            <button
                              type="button"
                              onClick={() => void handleOpenActivity(u)}
                              title="View user activity and sessions"
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-xs text-slate-200 border border-slate-700"
                            >
                              <Activity className="w-3.5 h-3.5" />
                              Activity
                            </button>

                            <button
                              type="button"
                              disabled={isSelf && u.is_active}
                              onClick={() => handleToggleActive(u)}
                              title={
                                isSelf && u.is_active
                                  ? 'You cannot deactivate your own active admin account'
                                  : u.is_active
                                  ? 'Deactivate user'
                                  : 'Activate user'
                              }
                              className={`inline-flex items-center gap-1 px-2.5 py-1 rounded text-xs border disabled:opacity-40 disabled:cursor-not-allowed ${
                                u.is_active
                                  ? 'bg-rose-500/10 hover:bg-rose-500/20 text-rose-300 border-rose-500/30'
                                  : 'bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-300 border-emerald-500/30'
                              }`}
                            >
                              {u.is_active ? (
                                <>
                                  <UserX className="w-3.5 h-3.5" />
                                  Deactivate
                                </>
                              ) : (
                                <>
                                  <UserCheck className="w-3.5 h-3.5" />
                                  Activate
                                </>
                              )}
                            </button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            {/* Pagination */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-2 border-t border-slate-800/80 text-xs text-slate-400">
              <div>
                Showing page <span className="text-slate-200 font-medium">{usersData.page}</span> of{' '}
                <span className="text-slate-200 font-medium">{usersData.total_pages}</span> (
                <span className="text-slate-200 font-medium">{usersData.total}</span> total users)
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={usersData.page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 disabled:opacity-40"
                >
                  <ChevronLeft className="w-3.5 h-3.5" />
                  Previous
                </button>
                <button
                  type="button"
                  disabled={usersData.page >= usersData.total_pages}
                  onClick={() => setPage((p) => Math.min(usersData.total_pages, p + 1))}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 disabled:opacity-40"
                >
                  Next
                  <ChevronRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          </>
        )}
      </Card>

      {/* Invitations Management */}
      <Card className="p-5 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-100">Team Invitations</h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Single-use onboarding invitations. Resend expires old tokens or revoke pending links anytime.
            </p>
          </div>
          <button
            type="button"
            onClick={() => void loadSettingsAndInvites()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-200 border border-slate-700"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Reload
          </button>
        </div>

        {loadingInvites ? (
          <LoadingState label="Loading invitations..." />
        ) : invitations.length === 0 ? (
          <div className="py-8 text-center text-sm text-slate-400">
            No invitations have been issued yet.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead>
                <tr className="border-b border-slate-800 text-xs uppercase tracking-wider text-slate-400">
                  <th className="py-2.5 pr-4">Invitee</th>
                  <th className="py-2.5 px-3">Assigned Role</th>
                  <th className="py-2.5 px-3">Status</th>
                  <th className="py-2.5 px-3">Expires</th>
                  <th className="py-2.5 pl-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {invitations.map((inv) => (
                  <tr key={inv.id} className="hover:bg-slate-900/40">
                    <td className="py-3 pr-4">
                      <div className="font-medium text-slate-100">{inv.full_name}</div>
                      <div className="text-xs text-slate-400">{inv.email}</div>
                    </td>
                    <td className="py-3 px-3">
                      <span
                        className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium border ${
                          ROLE_BADGE_STYLES[inv.role] || ROLE_BADGE_STYLES.developer
                        }`}
                      >
                        {ROLE_LABELS[inv.role] || inv.role}
                      </span>
                    </td>
                    <td className="py-3 px-3">
                      <span
                        className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium border capitalize ${
                          INVITE_STATUS_STYLES[inv.status] || INVITE_STATUS_STYLES.expired
                        }`}
                      >
                        {inv.status}
                      </span>
                    </td>
                    <td className="py-3 px-3 text-xs text-slate-400 whitespace-nowrap">
                      {formatDate(inv.expires_at)}
                    </td>
                    <td className="py-3 pl-3">
                      <div className="flex items-center justify-end gap-2">
                        {(inv.status === 'pending' || inv.status === 'expired') && (
                          <button
                            type="button"
                            onClick={() => void handleResendInvite(inv)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-indigo-500/15 hover:bg-indigo-500/25 text-xs text-indigo-300 border border-indigo-500/30"
                          >
                            <RefreshCw className="w-3 h-3" />
                            Resend
                          </button>
                        )}
                        {inv.status === 'pending' && (
                          <button
                            type="button"
                            onClick={() => handleRevokeInvite(inv)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-rose-500/10 hover:bg-rose-500/20 text-xs text-rose-300 border border-rose-500/30"
                          >
                            <Ban className="w-3 h-3" />
                            Revoke
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Invite User Modal */}
      {showInviteModal && (
        <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="w-full max-w-md rounded-xl bg-[#0f1623] border border-slate-800 p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-semibold text-slate-100">Invite Team Member</h3>
              <button
                type="button"
                onClick={() => setShowInviteModal(false)}
                className="text-slate-400 hover:text-slate-200"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            {inviteError && <StatusBanner tone="error" title="Invitation error" message={inviteError} />}
            <form onSubmit={(e) => void handleCreateInvite(e)} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">Full Name</label>
                <input
                  type="text"
                  required
                  value={inviteName}
                  onChange={(e) => setInviteName(e.target.value)}
                  placeholder="Rajeshwari Kotoju"
                  className="w-full px-3 py-2 rounded-lg bg-[#090d16] border border-slate-800 text-sm text-slate-100 focus:outline-none focus:border-indigo-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">Email Address</label>
                <input
                  type="email"
                  required
                  value={inviteEmail}
                  onChange={(e) => setInviteEmail(e.target.value)}
                  placeholder="member@company.com"
                  className="w-full px-3 py-2 rounded-lg bg-[#090d16] border border-slate-800 text-sm text-slate-100 focus:outline-none focus:border-indigo-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">Role</label>
                <select
                  value={inviteRole}
                  onChange={(e) => setInviteRole(e.target.value as SystemRole)}
                  className="w-full px-3 py-2 rounded-lg bg-[#090d16] border border-slate-800 text-sm text-slate-100 focus:outline-none focus:border-indigo-500"
                >
                  <option value="developer">Developer (code review, replay, team conventions)</option>
                  <option value="team_lead">Team Lead (manage projects, Team DNA, audit history)</option>
                  <option value="viewer">Viewer (read-only dashboards and reports)</option>
                  <option value="admin">Admin (full user, role & security governance)</option>
                </select>
              </div>
              {workspaces.length > 0 && (
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1.5">Workspace</label>
                  <select
                    value={inviteWorkspaceId}
                    onChange={(e) => setInviteWorkspaceId(e.target.value)}
                    className="w-full px-3 py-2 rounded-lg bg-[#090d16] border border-slate-800 text-sm text-slate-100 focus:outline-none focus:border-indigo-500"
                  >
                    <option value="">No initial workspace assignment</option>
                    {workspaces.map((w) => (
                      <option key={w.id} value={w.id}>
                        {w.name}
                      </option>
                    ))}
                  </select>
                </div>
              )}
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowInviteModal(false)}
                  className="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-sm text-slate-200"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={inviting}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-sm font-medium text-white disabled:opacity-50"
                >
                  {inviting && <Loader2 className="w-4 h-4 animate-spin" />}
                  Send Invitation
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Edit User / Change Role Modal */}
      {editingUser && (
        <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="w-full max-w-md rounded-xl bg-[#0f1623] border border-slate-800 p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-semibold text-slate-100">Edit User Details & Role</h3>
              <button
                type="button"
                onClick={() => setEditingUser(null)}
                className="text-slate-400 hover:text-slate-200"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <p className="text-xs text-slate-400">{editingUser.email}</p>
            {editError && <StatusBanner tone="error" title="Update error" message={editError} />}
            <form onSubmit={(e) => void handleSaveEdit(e)} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">Full Name</label>
                <input
                  type="text"
                  required
                  value={editName}
                  onChange={(e) => setEditName(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg bg-[#090d16] border border-slate-800 text-sm text-slate-100 focus:outline-none focus:border-indigo-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">System Role</label>
                <select
                  value={editRole}
                  onChange={(e) => setEditRole(e.target.value as SystemRole)}
                  className="w-full px-3 py-2 rounded-lg bg-[#090d16] border border-slate-800 text-sm text-slate-100 focus:outline-none focus:border-indigo-500"
                >
                  <option value="admin">Admin</option>
                  <option value="team_lead">Team Lead</option>
                  <option value="developer">Developer</option>
                  <option value="viewer">Viewer</option>
                </select>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setEditingUser(null)}
                  className="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-sm text-slate-200"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={savingEdit}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-sm font-medium text-white disabled:opacity-50"
                >
                  {savingEdit && <Loader2 className="w-4 h-4 animate-spin" />}
                  Save Changes
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* User Activity Modal */}
      {activityUser && (
        <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="w-full max-w-2xl max-h-[85vh] flex flex-col rounded-xl bg-[#0f1623] border border-slate-800">
            <div className="flex items-center justify-between px-6 py-4 border-b border-slate-800">
              <div>
                <h3 className="text-lg font-semibold text-slate-100">
                  User Activity — {activityUser.name}
                </h3>
                <p className="text-xs text-slate-400">{activityUser.email}</p>
              </div>
              <button
                type="button"
                onClick={() => {
                  setActivityUser(null);
                  setActivityData(null);
                }}
                className="text-slate-400 hover:text-slate-200"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="p-6 overflow-y-auto space-y-6">
              {loadingActivity || !activityData ? (
                <LoadingState label="Loading activity logs & sessions..." />
              ) : (
                <>
                  <div>
                    <h4 className="text-sm font-semibold text-slate-200 mb-2">Recent Sessions</h4>
                    {activityData.sessions.length === 0 ? (
                      <p className="text-xs text-slate-400">No session history recorded.</p>
                    ) : (
                      <div className="space-y-2">
                        {activityData.sessions.map((s) => (
                          <div
                            key={s.id}
                            className="p-3 rounded-lg bg-[#090d16] border border-slate-800 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                          >
                            <div>
                              <div className="text-slate-200 font-medium">
                                IP: {s.ip_address || 'Unknown'} · Created {formatDate(s.created_at)}
                              </div>
                              <div className="text-slate-400 truncate max-w-md">
                                {s.user_agent || 'Unknown client'}
                              </div>
                            </div>
                            <span
                              className={`px-2 py-0.5 rounded border self-start sm:self-center ${
                                s.revoked_at
                                  ? 'bg-rose-500/15 text-rose-300 border-rose-500/30'
                                  : 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                              }`}
                            >
                              {s.revoked_at ? 'Revoked' : 'Active / Valid'}
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  <div>
                    <h4 className="text-sm font-semibold text-slate-200 mb-2">Audit Log Events</h4>
                    {activityData.audit_logs.length === 0 ? (
                      <p className="text-xs text-slate-400">No audit log events recorded for this user.</p>
                    ) : (
                      <div className="space-y-2">
                        {activityData.audit_logs.map((log) => (
                          <div
                            key={log.id}
                            className="p-3 rounded-lg bg-[#090d16] border border-slate-800 text-xs space-y-1"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-mono text-indigo-300">{log.action}</span>
                              <span className="text-slate-500">{formatDate(log.created_at)}</span>
                            </div>
                            <div className="text-slate-400">
                              Entity: {log.entity_type} {log.entity_id ? `(${log.entity_id})` : ''}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Confirmation Dialog */}
      {confirmState && (
        <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="w-full max-w-md rounded-xl bg-[#0f1623] border border-slate-800 p-6 space-y-4">
            <h3 className="text-lg font-semibold text-slate-100">{confirmState.title}</h3>
            <p className="text-sm text-slate-300 leading-relaxed">{confirmState.message}</p>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                disabled={confirmBusy}
                onClick={() => setConfirmState(null)}
                className="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-sm text-slate-200 disabled:opacity-50"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={confirmBusy}
                onClick={() => {
                  void (async () => {
                    setConfirmBusy(true);
                    try {
                      await confirmState.onConfirm();
                      setConfirmState(null);
                    } catch (err) {
                      setBanner({
                        tone: 'error',
                        title: 'Action failed',
                        message: err instanceof Error ? err.message : 'Unable to complete action.',
                      });
                      setConfirmState(null);
                    } finally {
                      setConfirmBusy(false);
                    }
                  })();
                }}
                className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium text-white disabled:opacity-50 ${
                  confirmState.destructive
                    ? 'bg-rose-600 hover:bg-rose-500'
                    : 'bg-indigo-600 hover:bg-indigo-500'
                }`}
              >
                {confirmBusy && <Loader2 className="w-4 h-4 animate-spin" />}
                {confirmState.confirmLabel}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
