import { CheckCircle2, Circle } from 'lucide-react';

export function checkPasswordRules(password: string) {
  return [
    { label: 'At least 10 characters', ok: password.length >= 10 },
    { label: 'One uppercase letter (A-Z)', ok: /[A-Z]/.test(password) },
    { label: 'One lowercase letter (a-z)', ok: /[a-z]/.test(password) },
    { label: 'One number (0-9)', ok: /\d/.test(password) },
    { label: 'One special character (!@#$...)', ok: /[^A-Za-z0-9\s]/.test(password) },
  ];
}

export function isPasswordStrong(password: string): boolean {
  return checkPasswordRules(password).every((r) => r.ok);
}

export function PasswordStrengthHint({ password }: { password: string }) {
  const rules = checkPasswordRules(password);
  return (
    <div className="mt-2 grid grid-cols-1 sm:grid-cols-2 gap-1.5 p-2.5 rounded-lg bg-[#090d16] border border-slate-800">
      {rules.map((rule) => (
        <div
          key={rule.label}
          className={`flex items-center gap-1.5 text-[11px] ${
            rule.ok ? 'text-emerald-300' : 'text-slate-500'
          }`}
        >
          {rule.ok ? (
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
          ) : (
            <Circle className="w-3.5 h-3.5 text-slate-600 shrink-0" />
          )}
          <span>{rule.label}</span>
        </div>
      ))}
    </div>
  );
}
