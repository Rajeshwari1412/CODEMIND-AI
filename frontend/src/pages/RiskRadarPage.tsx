import { useEffect, useState } from 'react';
import { ShieldAlert } from 'lucide-react';
import { Bar, BarChart, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Card, EmptyState, LoadingState, PageHeader, StatusBanner } from '../components/ui';
import { useAuth } from '../hooks/useAuth';
import { apiRequest } from '../services/api';

interface RepoRadar {
  repository_id: string;
  repository_name: string;
  language: string;
  total_findings: number;
  static_verified_by_severity: Record<string, number>;
  ai_suggested_by_severity: Record<string, number>;
  by_category: Array<{ category: string; static_verified: number; ai_suggested: number }>;
  applicable_conventions_count: number;
}

export function RiskRadarPage() {
  const { activeWorkspace } = useAuth();
  const [disclaimer, setDisclaimer] = useState('');
  const [repos, setRepos] = useState<RepoRadar[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!activeWorkspace) return;
    setLoading(true);
    apiRequest<{ disclaimer: string; repositories: RepoRadar[] }>(
      `/analytics/risk-radar?workspace_id=${activeWorkspace.id}`
    )
      .then((data) => {
        setDisclaimer(data.disclaimer || '');
        setRepos(data.repositories || []);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load Risk Radar'))
      .finally(() => setLoading(false));
  }, [activeWorkspace]);

  if (!activeWorkspace) {
    return (
      <EmptyState
        icon={ShieldAlert}
        title="No workspace selected"
        description="Select a workspace to inspect repository risk radar."
      />
    );
  }

  return (
    <div>
      <PageHeader
        title="Review Risk Radar"
        subtitle="Repository-level risk triage separating Ruff/Bandit verified findings from AI-suggested findings"
      />

      {disclaimer && (
        <div className="mb-5">
          <StatusBanner tone="info" title="Triage Disclaimer" message={disclaimer} />
        </div>
      )}
      {error && <StatusBanner tone="error" title="Error" message={error} />}
      {loading && <LoadingState />}

      {!loading && repos.length === 0 && (
        <EmptyState
          icon={ShieldAlert}
          title="No repositories found"
          description="Register repositories and run code reviews to view repository risk distributions."
        />
      )}

      {!loading && repos.length > 0 && (
        <div className="space-y-5">
          {repos.map((r) => (
            <Card key={r.repository_id} className="p-5">
              <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
                <div>
                  <h3 className="text-base font-semibold text-white">{r.repository_name}</h3>
                  <p className="text-xs text-slate-400">
                    Language: {r.language} · {r.applicable_conventions_count} applicable conventions ·{' '}
                    {r.total_findings} total finding(s)
                  </p>
                </div>
                <div className="flex gap-2 text-xs font-mono">
                  <span className="px-2 py-1 rounded bg-emerald-500/15 text-emerald-300">
                    Static Verified:{' '}
                    {Object.values(r.static_verified_by_severity).reduce((a, b) => a + b, 0)}
                  </span>
                  <span className="px-2 py-1 rounded bg-indigo-500/15 text-indigo-300">
                    AI Suggested: {Object.values(r.ai_suggested_by_severity).reduce((a, b) => a + b, 0)}
                  </span>
                </div>
              </div>

              {r.by_category.length === 0 ? (
                <p className="text-xs text-slate-500 py-4">No findings recorded for this repository yet.</p>
              ) : (
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={r.by_category}>
                      <XAxis dataKey="category" stroke="#94a3b8" fontSize={11} />
                      <YAxis stroke="#94a3b8" fontSize={11} allowDecimals={false} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: '#0f1623',
                          borderColor: '#334155',
                          fontSize: '12px',
                        }}
                      />
                      <Legend />
                      <Bar dataKey="static_verified" name="Static Analysis Verified" fill="#10b981" />
                      <Bar dataKey="ai_suggested" name="AI / Memory Suggested" fill="#6366f1" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
