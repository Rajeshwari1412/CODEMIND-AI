import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Brain, MailCheck, ShieldCheck } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { apiRequest } from '../services/api';

export function LoginPage() {
  const { login, setupStatus } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [resending, setResending] = useState(false);
  const [resendMsg, setResendMsg] = useState('');
  const [devVerifyUrl, setDevVerifyUrl] = useState<string | null>(null);

  const needsVerification = error.toLowerCase().includes('verify your email');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setResendMsg('');
    setDevVerifyUrl(null);
    setSubmitting(true);
    try {
      await login(email.trim(), password);
      navigate('/dashboard');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Login failed');
    } finally {
      setSubmitting(false);
    }
  };

  const handleResendVerification = async () => {
    if (!email.trim()) return;
    setResending(true);
    setResendMsg('');
    setDevVerifyUrl(null);
    try {
      const res = await apiRequest<{ message: string; dev_verification_url?: string }>(
        '/auth/resend-verification',
        {
          method: 'POST',
          body: JSON.stringify({ email: email.trim() }),
        }
      );
      setResendMsg(res.message);
      if (res.dev_verification_url) {
        setDevVerifyUrl(res.dev_verification_url);
      }
    } catch (err) {
      setResendMsg(err instanceof Error ? err.message : 'Failed to resend verification link.');
    } finally {
      setResending(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#090d16] px-4">
      <div className="w-full max-w-md bg-[#0f1623] border border-slate-800 rounded-2xl p-7">
        <div className="flex items-center gap-2.5 mb-6">
          <div className="w-9 h-9 rounded-lg bg-indigo-600/20 border border-indigo-500/40 flex items-center justify-center">
            <Brain className="w-5 h-5 text-indigo-400" />
          </div>
          <div>
            <h1 className="text-lg font-semibold text-white">Sign in to CodeMind AI</h1>
            <p className="text-xs text-slate-400">Access your persistent engineering workspaces</p>
          </div>
        </div>

        {setupStatus && !setupStatus.admin_exists && (
          <div className="mb-4 p-3.5 rounded-xl bg-indigo-500/10 border border-indigo-500/30 flex items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-xs text-indigo-200">
              <ShieldCheck className="w-4 h-4 text-indigo-400 shrink-0" />
              <span>No administrator configured yet.</span>
            </div>
            <Link
              to="/setup"
              className="text-xs font-semibold text-indigo-300 hover:text-indigo-200 whitespace-nowrap"
            >
              Run Admin Setup →
            </Link>
          </div>
        )}

        {error && (
          <div className="mb-4 p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300 space-y-2">
            <div>{error}</div>
            {needsVerification && (
              <div className="pt-2 border-t border-rose-500/25 flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={handleResendVerification}
                  disabled={resending}
                  className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded bg-indigo-600 hover:bg-indigo-500 text-white font-medium disabled:opacity-50"
                >
                  <MailCheck className="w-3.5 h-3.5" />
                  {resending ? 'Sending link...' : 'Resend Verification Link'}
                </button>
                <Link
                  to={`/verify-email?email=${encodeURIComponent(email.trim())}`}
                  className="text-indigo-300 hover:text-indigo-200 underline"
                >
                  Open Verification Page
                </Link>
              </div>
            )}
          </div>
        )}

        {resendMsg && (
          <div className="mb-4 p-3 rounded-lg bg-indigo-500/10 border border-indigo-500/30 text-xs text-indigo-200 space-y-1.5">
            <div>{resendMsg}</div>
            {devVerifyUrl && (
              <a
                href={devVerifyUrl}
                className="inline-block px-3 py-1.5 rounded bg-emerald-600 hover:bg-emerald-500 text-white font-medium"
              >
                Verify Email Now →
              </a>
            )}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@company.com"
              className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3.5 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-indigo-500"
            />
          </div>
          <div>
            <div className="flex items-center justify-between mb-1.5">
              <label className="block text-xs font-medium text-slate-300">Password</label>
              <Link to="/forgot-password" className="text-[11px] text-indigo-400 hover:text-indigo-300">
                Forgot password?
              </Link>
            </div>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3.5 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-indigo-500"
            />
          </div>
          <button
            type="submit"
            disabled={submitting}
            className="w-full py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition-colors disabled:opacity-50"
          >
            {submitting ? 'Signing in...' : 'Sign In'}
          </button>
        </form>

        <div className="mt-5 pt-4 border-t border-slate-800 flex items-center justify-between text-xs text-slate-400">
          <Link to="/verify-email" className="text-slate-300 hover:text-white">
            Verify Email
          </Link>
          {setupStatus?.allow_public_registration && (
            <Link to="/register" className="text-indigo-400 hover:text-indigo-300 font-medium">
              Create Account →
            </Link>
          )}
        </div>
      </div>
    </div>
  );
}
