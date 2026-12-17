import { useEffect, useState } from 'react';
import { CheckCircle2, Settings, XCircle } from 'lucide-react';
import { Card, EmptyState, LoadingState, PageHeader } from '../components/ui';
import { useAuth } from '../hooks/useAuth';
import { apiRequest } from '../services/api';
import { HealthStatus } from '../types';

export function SettingsPage() {
  const { activeWorkspace } = useAuth();
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest<HealthStatus>('/health')
      .then(setHealth)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  if (!activeWorkspace) {
    return (
      <EmptyState
        icon={Settings}
        title="No workspace selected"
        description="Select a workspace to inspect settings and integration status."
      />
    );
  }

  return (
    <div>
      <PageHeader
        title="Workspace Settings & System Health"
        subtitle="Isolated Hindsight bank configuration and live integration diagnostics"
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card className="p-5 space-y-3">
          <h2 className="text-sm font-semibold text-slate-200">Workspace Isolation</h2>
          <div className="text-xs space-y-2">
            <div>
              <span className="text-slate-400">Workspace Name: </span>
              <span className="text-slate-100 font-medium">{activeWorkspace.name}</span>
            </div>
            <div>
              <span className="text-slate-400">Workspace ID: </span>
              <span className="font-mono text-slate-300">{activeWorkspace.id}</span>
            </div>
            <div>
              <span className="text-slate-400">Isolated Hindsight Bank ID: </span>
              <span className="font-mono text-indigo-300">{activeWorkspace.hindsight_bank_id}</span>
            </div>
            <div>
              <span className="text-slate-400">Your Role: </span>
              <span className="uppercase font-mono text-emerald-300">{activeWorkspace.role}</span>
            </div>
          </div>
        </Card>

        <Card className="p-5">
          <h2 className="text-sm font-semibold text-slate-200 mb-3">
            Live Integration Status (/api/health)
          </h2>
          {loading ? (
            <LoadingState label="Checking system integrations..." />
          ) : health ? (
            <div className="space-y-3 text-xs">
              {[
                {
                  label: 'PostgreSQL / Database',
                  ok: health.database_connected,
                  detail: health.database_connected ? 'Connected' : 'Unavailable',
                },
                {
                  label: 'Hindsight Persistent Memory',
                  ok: health.hindsight_configured,
                  detail: health.hindsight_configured
                    ? `Configured (${health.hindsight_base_url})`
                    : 'Not configured — set HINDSIGHT_API_KEY in .env',
                },
                {
                  label: 'LLM Provider',
                  ok: health.llm_configured,
                  detail: health.llm_configured
                    ? `${health.llm_provider} (${health.llm_model})`
                    : `Not configured — set GROQ_API_KEY in .env (fallback: Ruff + Bandit)`,
                },
              ].map((item) => (
                <div
                  key={item.label}
                  className="flex items-center justify-between p-3 rounded-lg bg-[#090d16] border border-slate-800"
                >
                  <div>
                    <div className="font-medium text-slate-200">{item.label}</div>
                    <div className="text-slate-400 mt-0.5">{item.detail}</div>
                  </div>
                  {item.ok ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                  ) : (
                    <XCircle className="w-4 h-4 text-amber-400 shrink-0" />
                  )}
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-rose-300">Unable to reach backend /api/health endpoint.</p>
          )}
        </Card>
      </div>
    </div>
  );
}
