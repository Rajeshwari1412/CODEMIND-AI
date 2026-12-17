import React, { useEffect, useState } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import { ShieldCheck } from 'lucide-react';
import {
  isPasswordStrong,
  PasswordStrengthHint,
} from '../components/PasswordStrengthHint';
import { LoadingState } from '../components/ui';
import { useAuth } from '../hooks/useAuth';

export function AdminSetupPage() {
  const { user, setupStatus, loading, setupAdmin } = useAuth();
  const navigate = useNavigate();
  const [name, setName] = useState('Raju Perumalla');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!loading && setupStatus?.admin_exists) {
      navigate(user ? '/dashboard' : '/login', { replace: true });
    }
  }, [loading, setupStatus, user, navigate]);

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#090d16]">
        <LoadingState label="Checking system initialization..." />
      </div>
    );
  }

  if (setupStatus?.admin_exists) {
    return <Navigate to={user ? '/dashboard' : '/login'} replace />;
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (!isPasswordStrong(password)) {
      setError('Please choose a password that meets all strength requirements.');
      return;
    }
    if (password !== confirmPassword) {
      setError('Password and confirmation password do not match.');
      return;
    }
    setSubmitting(true);
    try {
      await setupAdmin(name.trim(), email.trim(), password, confirmPassword);
      navigate('/dashboard', { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Initial admin setup failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#090d16] px-4 py-10">
      <div className="w-full max-w-lg bg-[#0f1623] border border-slate-800 rounded-2xl p-7">
        <div className="flex items-center gap-3 mb-5">
          <div className="w-10 h-10 rounded-lg bg-indigo-600/20 border border-indigo-500/40 flex items-center justify-center">
            <ShieldCheck className="w-5 h-5 text-indigo-400" />
          </div>
          <div>
            <h1 className="text-lg font-semibold text-white">Initial Administrator Setup</h1>
            <p className="text-xs text-slate-400">
              One-time setup to create the primary CodeMind AI administrator account
            </p>
          </div>
        </div>

        <div className="mb-5 p-3 rounded-lg bg-indigo-500/10 border border-indigo-500/25 text-xs text-indigo-200">
          This setup route locks automatically as soon as the first Administrator account is created.
        </div>

        {error && (
          <div className="mb-4 p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Administrator Full Name
            </label>
            <input
              type="text"
              required
              minLength={2}
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3.5 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-indigo-500"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Administrator Email Address
            </label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="Enter your administrator email"
              className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3.5 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-indigo-500"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Create Private Password
            </label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Create a strong private password"
              className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3.5 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-indigo-500"
            />
            <PasswordStrengthHint password={password} />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Confirm Password
            </label>
            <input
              type="password"
              required
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Re-enter your password"
              className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3.5 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-indigo-500"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition-colors disabled:opacity-50"
          >
            {submitting ? 'Creating Administrator Account...' : 'Complete Admin Setup'}
          </button>
        </form>
      </div>
    </div>
  );
}
