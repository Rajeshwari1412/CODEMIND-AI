import React, { useState } from 'react';
import { CheckCircle2, UserCircle2 } from 'lucide-react';
import { Card, PageHeader, StatusBanner } from '../components/ui';
import { useAuth } from '../hooks/useAuth';
import { apiRequest } from '../services/api';

export function ProfilePage() {
  const { user, refreshSession, activeWorkspace } = useAuth();
  const [name, setName] = useState(user?.name || '');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    setSaving(true);
    try {
      await apiRequest('/auth/profile', {
        method: 'PATCH',
        body: JSON.stringify({ name: name.trim() }),
      });
      await refreshSession();
      setSuccess('Profile updated successfully.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update profile.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="User Profile"
        subtitle="Manage your personal identity, verification status, and active workspace role"
      />

      {error && (
        <div className="mb-4">
          <StatusBanner tone="error" title="Profile Error" message={error} />
        </div>
      )}
      {success && (
        <div className="mb-4">
          <StatusBanner tone="success" title="Saved" message={success} />
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card className="p-5">
          <h2 className="text-sm font-semibold text-slate-200 mb-4 flex items-center gap-2">
            <UserCircle2 className="w-4 h-4 text-indigo-400" />
            Profile Details
          </h2>
          <form onSubmit={handleSave} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Full Name</label>
              <input
                type="text"
                required
                minLength={2}
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3.5 py-2 text-sm text-slate-100"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Email</label>
              <input
                type="email"
                disabled
                value={user?.email || ''}
                className="w-full bg-[#090d16]/60 border border-slate-800 rounded-lg px-3.5 py-2 text-sm text-slate-400"
              />
            </div>
            <button
              type="submit"
              disabled={saving}
              className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium disabled:opacity-50"
            >
              {saving ? 'Saving...' : 'Save Profile'}
            </button>
          </form>
        </Card>

        <Card className="p-5 space-y-3 text-xs">
          <h2 className="text-sm font-semibold text-slate-200">Account Verification & Role</h2>
          <div className="flex items-center justify-between py-2 border-b border-slate-800">
            <span className="text-slate-400">System Role</span>
            <span className="px-2.5 py-0.5 rounded bg-indigo-500/15 text-indigo-300 font-mono uppercase">
              {user?.role}
            </span>
          </div>
          <div className="flex items-center justify-between py-2 border-b border-slate-800">
            <span className="text-slate-400">Email Verification</span>
            <span className="inline-flex items-center gap-1 text-emerald-300 font-medium">
              <CheckCircle2 className="w-3.5 h-3.5" />
              {user?.is_verified ? 'Verified' : 'Pending'}
            </span>
          </div>
          <div className="flex items-center justify-between py-2 border-b border-slate-800">
            <span className="text-slate-400">Active Workspace</span>
            <span className="text-slate-200">
              {activeWorkspace ? `${activeWorkspace.name} (${activeWorkspace.role})` : 'None'}
            </span>
          </div>
          <div className="flex items-center justify-between py-2">
            <span className="text-slate-400">Last Login</span>
            <span className="text-slate-300">
              {user?.last_login_at ? new Date(user.last_login_at).toLocaleString() : 'Current session'}
            </span>
          </div>
        </Card>
      </div>
    </div>
  );
}
