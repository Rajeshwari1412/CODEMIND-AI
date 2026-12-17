import React, { useState } from 'react';
import { KeyRound, ShieldCheck } from 'lucide-react';
import {
  isPasswordStrong,
  PasswordStrengthHint,
} from '../components/PasswordStrengthHint';
import { Card, PageHeader, StatusBanner } from '../components/ui';
import { useAuth } from '../hooks/useAuth';
import { apiRequest } from '../services/api';

export function AccountSettingsPage() {
  const { user, logout } = useAuth();
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    if (!isPasswordStrong(newPassword)) {
      setError('New password does not meet all strength requirements.');
      return;
    }
    if (newPassword !== confirmPassword) {
      setError('New password and confirmation password do not match.');
      return;
    }
    setSubmitting(true);
    try {
      const res = await apiRequest<{ message: string }>('/auth/change-password', {
        method: 'POST',
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
          confirm_password: confirmPassword,
        }),
      });
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
      setSuccess(res.message);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to change password.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Account Settings & Security"
        subtitle="Change your password and manage your active browser session"
      />

      {error && (
        <div className="mb-4">
          <StatusBanner tone="error" title="Security Error" message={error} />
        </div>
      )}
      {success && (
        <div className="mb-4">
          <StatusBanner tone="success" title="Updated" message={success} />
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card className="p-5">
          <h2 className="text-sm font-semibold text-slate-200 mb-4 flex items-center gap-2">
            <KeyRound className="w-4 h-4 text-indigo-400" />
            Change Password
          </h2>
          <form onSubmit={handleChangePassword} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Current Password
              </label>
              <input
                type="password"
                required
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3.5 py-2 text-sm text-slate-100"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                New Password
              </label>
              <input
                type="password"
                required
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3.5 py-2 text-sm text-slate-100"
              />
              <PasswordStrengthHint password={newPassword} />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Confirm New Password
              </label>
              <input
                type="password"
                required
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3.5 py-2 text-sm text-slate-100"
              />
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium disabled:opacity-50"
            >
              {submitting ? 'Updating...' : 'Update Password'}
            </button>
          </form>
        </Card>

        <Card className="p-5 space-y-4 text-xs">
          <h2 className="text-sm font-semibold text-slate-200 flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-emerald-400" />
            Session & Security Status
          </h2>
          <p className="text-slate-400 leading-relaxed">
            Your session is backed by a server-side session record in PostgreSQL, an `HttpOnly`, `SameSite=Lax` cookie, and CSRF token verification. Changing or resetting your password automatically revokes other active sessions.
          </p>
          <div className="p-3 rounded-lg bg-[#090d16] border border-slate-800 space-y-1">
            <div>Account: <span className="text-slate-200">{user?.email}</span></div>
            <div>Status: <span className="text-emerald-300">{user?.is_active ? 'Active' : 'Inactive'}</span></div>
          </div>
          <button
            type="button"
            onClick={logout}
            className="px-4 py-2 rounded-lg bg-rose-600/20 hover:bg-rose-600/30 border border-rose-500/30 text-rose-300 text-xs font-medium"
          >
            Sign Out Current Session
          </button>
        </Card>
      </div>
    </div>
  );
}
