import React from 'react';
import { AlertTriangle, CheckCircle2, Info, Loader2 } from 'lucide-react';

export function SeverityBadge({ severity }: { severity: string }) {
  const styles: Record<string, string> = {
    critical: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
    high: 'bg-orange-500/15 text-orange-300 border-orange-500/30',
    medium: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    low: 'bg-sky-500/15 text-sky-300 border-sky-500/30',
    informational: 'bg-slate-700/50 text-slate-300 border-slate-600/50',
  };
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium border uppercase tracking-wide ${
        styles[severity.toLowerCase()] || styles.informational
      }`}
    >
      {severity}
    </span>
  );
}

export function SourceTypeBadge({ sourceType }: { sourceType: string }) {
  const config: Record<string, { label: string; cls: string }> = {
    static_analysis: {
      label: 'Static Analysis Verified',
      cls: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    },
    team_memory: {
      label: 'Hindsight Team Memory',
      cls: 'bg-violet-500/15 text-violet-300 border-violet-500/30',
    },
    hybrid: {
      label: 'Static + Team Memory',
      cls: 'bg-indigo-500/15 text-indigo-300 border-indigo-500/30',
    },
    general_ai: {
      label: 'General Engineering AI',
      cls: 'bg-slate-700/60 text-slate-300 border-slate-600',
    },
  };
  const item = config[sourceType] || config.general_ai;
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium border ${item.cls}`}>
      {item.label}
    </span>
  );
}

export function Card({
  children,
  className = '',
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={`bg-[#0f1623] border border-slate-800/90 rounded-xl ${className}`}>
      {children}
    </div>
  );
}

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: string;
  subtitle: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-6 border-b border-slate-800/80 mb-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-100 tracking-tight">{title}</h1>
        <p className="text-sm text-slate-400 mt-1">{subtitle}</p>
      </div>
      {actions && <div className="flex items-center gap-2.5 flex-wrap">{actions}</div>}
    </div>
  );
}

export function StatusBanner({
  tone = 'warning',
  title,
  message,
}: {
  tone?: 'warning' | 'error' | 'info' | 'success';
  title: string;
  message: string;
}) {
  const styles = {
    warning: 'bg-amber-500/10 border-amber-500/30 text-amber-200',
    error: 'bg-rose-500/10 border-rose-500/30 text-rose-200',
    info: 'bg-indigo-500/10 border-indigo-500/30 text-indigo-200',
    success: 'bg-emerald-500/10 border-emerald-500/30 text-emerald-200',
  }[tone];

  const Icon =
    tone === 'success' ? CheckCircle2 : tone === 'info' ? Info : AlertTriangle;

  return (
    <div className={`flex items-start gap-3 p-4 rounded-xl border text-sm ${styles}`}>
      <Icon className="w-4 h-4 mt-0.5 shrink-0" />
      <div>
        <div className="font-medium">{title}</div>
        <div className="opacity-90 mt-0.5">{message}</div>
      </div>
    </div>
  );
}

export function LoadingState({ label = 'Loading workspace data...' }: { label?: string }) {
  return (
    <div className="flex flex-col items-center justify-center py-16 text-slate-400">
      <Loader2 className="w-6 h-6 animate-spin text-indigo-400 mb-3" />
      <p className="text-sm">{label}</p>
    </div>
  );
}

export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
}: {
  icon: React.ComponentType<{ className?: string }>;
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <Card className="p-10 text-center">
      <div className="w-11 h-11 rounded-xl bg-slate-800/80 border border-slate-700/70 flex items-center justify-center mx-auto mb-4">
        <Icon className="w-5 h-5 text-indigo-400" />
      </div>
      <h3 className="text-base font-medium text-slate-200">{title}</h3>
      <p className="text-sm text-slate-400 max-w-md mx-auto mt-1.5">{description}</p>
      {action && <div className="mt-5 flex justify-center">{action}</div>}
    </Card>
  );
}
