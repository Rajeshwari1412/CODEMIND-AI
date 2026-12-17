import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { CheckCircle2, MailCheck, UserCheck, XCircle } from 'lucide-react';
import {
  isPasswordStrong,
  PasswordStrengthHint,
} from '../components/PasswordStrengthHint';
import { LoadingState } from '../components/ui';
import { apiRequest } from '../services/api';
import { InvitationValidation } from '../types';

export function AcceptInvitationPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const token = searchParams.get('token') || '';
  const [loading, setLoading] = useState(Boolean(token));
  const [inviteInfo, setInviteInfo] = useState<InvitationValidation | null>(null);
  const [validationError, setValidationError] = useState(
    token ? '' : 'Missing invitation token. Please open the full invitation link.'
  );
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState('');
  const [acceptedMsg, setAcceptedMsg] = useState('');

  useEffect(() => {
    if (!token) return;
    setLoading(true);
    apiRequest<InvitationValidation>(
      `/auth/invitations/validate?token=${encodeURIComponent(token)}`
    )
      .then((info) => {
        setInviteInfo(info);
        setFullName(info.full_name);
      })
      .catch((err) => {
        setValidationError(err instanceof Error ? err.message : 'Invalid invitation link.');
      })
      .finally(() => setLoading(false));
  }, [token]);

  const handleAccept = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitError('');
    if (!isPasswordStrong(password)) {
      setSubmitError('Please create a password meeting all strength requirements.');
      return;
    }
    if (password !== confirmPassword) {
      setSubmitError('Password and confirmation password do not match.');
      return;
    }
    setSubmitting(true);
    try {
      const resp = await apiRequest<{ message: string }>('/auth/invitations/accept', {
        method: 'POST',
        body: JSON.stringify({
          token,
          full_name: fullName.trim(),
          password,
          confirm_password: confirmPassword,
        }),
      });
      setAcceptedMsg(resp.message);
      setTimeout(() => navigate('/login'), 1800);
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : 'Failed to accept invitation.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#090d16] px-4 py-10">
      <div className="w-full max-w-lg bg-[#0f1623] border border-slate-800 rounded-2xl p-7 space-y-5">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg bg-indigo-600/20 border border-indigo-500/40 flex items-center justify-center">
            <UserCheck className="w-5 h-5 text-indigo-400" />
          </div>
          <div>
            <h1 className="text-lg font-semibold text-white">Accept Team Invitation</h1>
            <p className="text-xs text-slate-400">
              Verify your email and create your private CodeMind AI password
            </p>
          </div>
        </div>

        {loading && <LoadingState label="Validating single-use invitation..." />}

        {!loading && validationError && (
          <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 space-y-2">
            <div className="flex items-center gap-2 text-rose-300 text-sm font-medium">
              <XCircle className="w-4 h-4" />
              Invitation Unavailable
            </div>
            <p className="text-xs text-slate-300">{validationError}</p>
            <Link to="/login" className="inline-block text-xs text-indigo-400 hover:text-indigo-300">
              ← Go to Sign In
            </Link>
          </div>
        )}

        {!loading && acceptedMsg && (
          <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/30 space-y-2">
            <div className="flex items-center gap-2 text-emerald-300 text-sm font-medium">
              <CheckCircle2 className="w-4 h-4" />
              Account Activated
            </div>
            <p className="text-xs text-slate-300">{acceptedMsg}</p>
            <Link
              to="/login"
              className="inline-block mt-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium"
            >
              Sign In Now →
            </Link>
          </div>
        )}

        {!loading && inviteInfo && !acceptedMsg && (
          <>
            <div className="p-3.5 rounded-xl bg-[#090d16] border border-slate-800 space-y-1.5 text-xs">
              <div className="flex items-center gap-1.5 text-emerald-300 font-medium">
                <MailCheck className="w-4 h-4" />
                Email Verified via Invitation: {inviteInfo.email}
              </div>
              <div className="text-slate-400">
                Assigned Role:{' '}
                <span className="font-mono uppercase text-indigo-300">{inviteInfo.role}</span>
                {inviteInfo.workspace_name ? ` · Workspace: ${inviteInfo.workspace_name}` : ''}
              </div>
            </div>

            {submitError && (
              <div className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300">
                {submitError}
              </div>
            )}

            <form onSubmit={handleAccept} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">
                  Full Name
                </label>
                <input
                  type="text"
                  required
                  minLength={2}
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3.5 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-indigo-500"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">
                  Create Your Password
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
                {submitting ? 'Activating Account...' : 'Verify Email & Create Account'}
              </button>
            </form>
          </>
        )}
      </div>
    </div>
  );
}
