import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { CheckCircle2, MailCheck, XCircle } from 'lucide-react';
import { LoadingState } from '../components/ui';
import { apiRequest } from '../services/api';

export function VerifyEmailPage() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get('token') || '';
  const initialEmail = searchParams.get('email') || '';
  const [status, setStatus] = useState<'idle' | 'verifying' | 'success' | 'error'>(
    token ? 'verifying' : 'idle'
  );
  const [message, setMessage] = useState('');
  const [manualToken, setManualToken] = useState('');
  const [resendEmail, setResendEmail] = useState(initialEmail);
  const [resendInfo, setResendInfo] = useState('');
  const [devUrl, setDevUrl] = useState<string | null>(null);

  const verifyWithToken = async (rawToken: string) => {
    if (!rawToken.trim()) return;
    setStatus('verifying');
    setMessage('');
    try {
      const res = await apiRequest<{ message: string }>('/auth/verify-email', {
        method: 'POST',
        body: JSON.stringify({ token: rawToken.trim() }),
      });
      setStatus('success');
      setMessage(res.message);
    } catch (err) {
      setStatus('error');
      setMessage(err instanceof Error ? err.message : 'Verification failed.');
    }
  };

  useEffect(() => {
    if (token) {
      verifyWithToken(token);
    }
  }, [token]);

  const handleManualSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await verifyWithToken(manualToken);
  };

  const handleResend = async (e: React.FormEvent) => {
    e.preventDefault();
    setResendInfo('');
    setDevUrl(null);
    try {
      const res = await apiRequest<{ message: string; dev_verification_url?: string }>(
        '/auth/resend-verification',
        {
          method: 'POST',
          body: JSON.stringify({ email: resendEmail.trim() }),
        }
      );
      setResendInfo(res.message);
      if (res.dev_verification_url) setDevUrl(res.dev_verification_url);
    } catch (err) {
      setResendInfo(err instanceof Error ? err.message : 'Could not resend verification email.');
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#090d16] px-4 py-10">
      <div className="w-full max-w-md bg-[#0f1623] border border-slate-800 rounded-2xl p-7 space-y-5">
        <div className="flex items-center gap-2.5">
          <MailCheck className="w-6 h-6 text-indigo-400" />
          <h1 className="text-lg font-semibold text-white">Email Verification</h1>
        </div>

        {status === 'verifying' && <LoadingState label="Verifying your email token..." />}

        {status === 'success' && (
          <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/30 space-y-2">
            <div className="flex items-center gap-2 text-emerald-300 text-sm font-medium">
              <CheckCircle2 className="w-4 h-4" />
              Email Verified
            </div>
            <p className="text-xs text-slate-300">{message}</p>
            <Link
              to="/login"
              className="inline-block mt-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium"
            >
              Sign In Now →
            </Link>
          </div>
        )}

        {status === 'error' && (
          <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 space-y-2">
            <div className="flex items-center gap-2 text-rose-300 text-sm font-medium">
              <XCircle className="w-4 h-4" />
              Verification Failed
            </div>
            <p className="text-xs text-slate-300">{message}</p>
          </div>
        )}

        {(status === 'idle' || status === 'error') && (
          <>
            <form onSubmit={handleResend} className="space-y-3 pt-2 border-t border-slate-800">
              <div className="text-xs text-slate-300 font-medium">
                Send or Resend Verification Link
              </div>
              <input
                type="email"
                required
                value={resendEmail}
                onChange={(e) => setResendEmail(e.target.value)}
                placeholder="you@company.com"
                className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3.5 py-2 text-sm text-slate-100"
              />
              <button
                type="submit"
                className="w-full py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium"
              >
                Send Verification Link
              </button>
              {resendInfo && <p className="text-xs text-indigo-300">{resendInfo}</p>}
              {devUrl && (
                <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/30 space-y-1.5 text-xs">
                  <div className="text-emerald-300 font-medium">
                    Local Dev Verification Ready:
                  </div>
                  <a
                    href={devUrl}
                    className="inline-block px-3 py-1.5 rounded bg-emerald-600 hover:bg-emerald-500 text-white font-medium"
                  >
                    Click to Verify Email →
                  </a>
                </div>
              )}
            </form>

            <form onSubmit={handleManualSubmit} className="space-y-2.5 pt-3 border-t border-slate-800">
              <div className="text-xs text-slate-400">Or paste a verification token manually:</div>
              <input
                type="text"
                value={manualToken}
                onChange={(e) => setManualToken(e.target.value)}
                placeholder="Paste verification token..."
                className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3.5 py-2 text-xs font-mono text-slate-100"
              />
              <button
                type="submit"
                disabled={!manualToken.trim()}
                className="w-full py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium disabled:opacity-50"
              >
                Verify Token
              </button>
            </form>
          </>
        )}

        <div className="text-xs text-slate-400">
          <Link to="/login" className="text-indigo-400 hover:text-indigo-300">
            ← Back to Sign In
          </Link>
        </div>
      </div>
    </div>
  );
}
