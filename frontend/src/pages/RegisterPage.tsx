import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Brain, CheckCircle2, Lock } from 'lucide-react';
import {
  isPasswordStrong,
  PasswordStrengthHint,
} from '../components/PasswordStrengthHint';
import { useAuth } from '../hooks/useAuth';
import { RegisterResult } from '../types';

export function RegisterPage() {
  const { register, setupStatus } = useAuth();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<RegisterResult | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (!isPasswordStrong(password)) {
      setError('Password does not meet all strength requirements.');
      return;
    }
    if (password !== confirmPassword) {
      setError('Password and confirmation password do not match.');
      return;
    }
    setSubmitting(true);
    try {
      const resp = await register(name.trim(), email.trim(), password, confirmPassword);
      setResult(resp);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Registration failed');
    } finally {
      setSubmitting(false);
    }
  };

  if (setupStatus && !setupStatus.admin_exists) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#090d16] px-4">
        <div className="w-full max-w-md bg-[#0f1623] border border-slate-800 rounded-2xl p-7 text-center space-y-4">
          <Lock className="w-8 h-8 text-indigo-400 mx-auto" />
          <h1 className="text-lg font-semibold text-white">Initial Setup Required</h1>
          <p className="text-xs text-slate-400">
            No administrator exists yet. Complete Initial Admin Setup before registering team accounts.
          </p>
          <Link
            to="/setup"
            className="inline-block w-full py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium"
          >
            Go to Admin Setup
          </Link>
        </div>
      </div>
    );
  }

  if (setupStatus && !setupStatus.allow_public_registration) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#090d16] px-4">
        <div className="w-full max-w-md bg-[#0f1623] border border-slate-800 rounded-2xl p-7 text-center space-y-4">
          <Lock className="w-8 h-8 text-amber-400 mx-auto" />
          <h1 className="text-lg font-semibold text-white">Public Registration Disabled</h1>
          <p className="text-xs text-slate-400">
            Self-registration is disabled by your workspace administrator. Ask an administrator for an invitation link, or sign in with an existing account.
          </p>
          <Link
            to="/login"
            className="inline-block w-full py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium"
          >
            Back to Sign In
          </Link>
        </div>
      </div>
    );
  }

  if (result) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#090d16] px-4">
        <div className="w-full max-w-md bg-[#0f1623] border border-slate-800 rounded-2xl p-7 space-y-4">
          <div className="flex items-center gap-2.5">
            <CheckCircle2 className="w-6 h-6 text-emerald-400 shrink-0" />
            <h1 className="text-lg font-semibold text-white">Registration Successful</h1>
          </div>
          <p className="text-xs text-slate-300 leading-relaxed">{result.message}</p>
          <div className="p-3 rounded-lg bg-[#090d16] border border-slate-800 text-xs text-slate-400">
            Account email: <span className="text-slate-100 font-medium">{result.email}</span>
          </div>
          {result.dev_verification_url && (
            <div className="p-3 rounded-lg bg-indigo-500/10 border border-indigo-500/30 text-xs space-y-1.5">
              <div className="font-semibold text-indigo-300">
                Local Dev Outbox Verification Link
              </div>
              <a
                href={result.dev_verification_url}
                className="text-indigo-200 underline break-all block"
              >
                {result.dev_verification_url}
              </a>
            </div>
          )}
          <Link
            to="/login"
            className="block text-center w-full py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium"
          >
            Continue to Sign In →
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#090d16] px-4 py-8">
      <div className="w-full max-w-md bg-[#0f1623] border border-slate-800 rounded-2xl p-7">
        <div className="flex items-center gap-2.5 mb-6">
          <div className="w-9 h-9 rounded-lg bg-indigo-600/20 border border-indigo-500/40 flex items-center justify-center">
            <Brain className="w-5 h-5 text-indigo-400" />
          </div>
          <div>
            <h1 className="text-lg font-semibold text-white">Create your CodeMind AI account</h1>
            <p className="text-xs text-slate-400">
              Email verification is required before signing in
            </p>
          </div>
        </div>

        {error && (
          <div className="mb-4 p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Full Name</label>
            <input
              type="text"
              required
              minLength={2}
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Alex Rivera"
              className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3.5 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-indigo-500"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Work Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="alex@company.com"
              className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3.5 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-indigo-500"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Password</label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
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
              placeholder="••••••••"
              className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3.5 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-indigo-500"
            />
          </div>
          <button
            type="submit"
            disabled={submitting}
            className="w-full py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition-colors disabled:opacity-50"
          >
            {submitting ? 'Creating Account...' : 'Create Account'}
          </button>
        </form>

        <div className="mt-5 pt-4 border-t border-slate-800 flex items-center justify-between text-xs text-slate-400">
          <span>Already registered?</span>
          <Link to="/login" className="text-indigo-400 hover:text-indigo-300 font-medium">
            Sign In →
          </Link>
        </div>
      </div>
    </div>
  );
}
