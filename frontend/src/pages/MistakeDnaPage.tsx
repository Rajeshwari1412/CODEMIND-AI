import { useEffect, useState } from 'react';
import { AlertOctagon, ShieldCheck } from 'lucide-react';
import { Card, EmptyState, LoadingState, PageHeader, SeverityBadge, StatusBanner } from '../components/ui';
import { useAuth } from '../hooks/useAuth';
import { apiRequest } from '../services/api';

interface MistakePattern {
  category: string;
  total_occurrences: number;
  verified_occurrences: number;
  affected_repositories: string[];
  recent_history: Array<{
    review_id: string;
    finding_id: string;
    title: string;
    severity: string;
    file_name: string;
    line_number?: number | null;
    repository: string;
    created_at: string;
  }>;
  previous_solutions: string[];
  preventive_practice: string;
}

export function MistakeDnaPage() {
  const { activeWorkspace } = useAuth();
  const [patterns, setPatterns] = useState<MistakePattern[]>([]);
  const [totalAnalyzed, setTotalAnalyzed] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!activeWorkspace) return;
    setLoading(true);
    apiRequest<{ total_findings_analyzed: number; patterns: MistakePattern[] }>(
      `/analytics/recurring-issues?workspace_id=${activeWorkspace.id}`
    )
      .then((data) => {
        setPatterns(data.patterns || []);
        setTotalAnalyzed(data.total_findings_analyzed || 0);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load Mistake DNA'))
      .finally(() => setLoading(false));
  }, [activeWorkspace]);

  if (!activeWorkspace) {
    return (
      <EmptyState
        icon={AlertOctagon}
        title="No workspace selected"
        description="Select a workspace to view recurring code-review patterns."
      />
    );
  }

  return (
    <div>
      <PageHeader
        title="Developer Mistake DNA"
        subtitle={`Workspace-wide recurring code-review patterns aggregated from ${totalAnalyzed} stored findings (no individual developer ranking)`}
      />

      {error && <StatusBanner tone="error" title="Error" message={error} />}
      {loading && <LoadingState />}

      {!loading && patterns.length === 0 && (
        <EmptyState
          icon={ShieldCheck}
          title="No recurring mistake patterns yet"
          description="Run code reviews and record developer feedback to surface recurring engineering patterns."
        />
      )}

      {!loading && patterns.length > 0 && (
        <div className="space-y-4">
          {patterns.map((p) => (
            <Card key={p.category} className="p-5">
              <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
                <div>
                  <h3 className="text-base font-semibold text-white capitalize">
                    {p.category.replace('_', ' ')}
                  </h3>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Affected repositories: {p.affected_repositories.join(', ')}
                  </p>
                </div>
                <div className="flex items-center gap-3 text-xs">
                  <span className="px-2.5 py-1 rounded bg-slate-800 text-slate-200 font-mono">
                    {p.total_occurrences} total
                  </span>
                  <span className="px-2.5 py-1 rounded bg-emerald-500/15 text-emerald-300 font-mono">
                    {p.verified_occurrences} verified
                  </span>
                </div>
              </div>

              <div className="p-3 rounded-lg bg-indigo-500/10 border border-indigo-500/25 text-xs text-indigo-200 mb-3">
                <span className="font-semibold">Preventive Practice: </span>
                {p.preventive_practice}
              </div>

              {p.previous_solutions.length > 0 && (
                <div className="mb-3">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-1.5">
                    Previous Team Solutions
                  </div>
                  <ul className="space-y-1 text-xs text-emerald-300 list-disc list-inside">
                    {p.previous_solutions.map((sol, idx) => (
                      <li key={idx}>{sol}</li>
                    ))}
                  </ul>
                </div>
              )}

              <div>
                <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-1.5">
                  Recent Occurrences
                </div>
                <div className="space-y-1.5">
                  {p.recent_history.map((h) => (
                    <div
                      key={h.finding_id}
                      className="flex items-center justify-between gap-2 p-2 rounded bg-[#090d16] border border-slate-800 text-xs"
                    >
                      <div className="flex items-center gap-2 min-w-0">
                        <SeverityBadge severity={h.severity} />
                        <span className="text-slate-200 truncate">{h.title}</span>
                      </div>
                      <span className="font-mono text-[11px] text-slate-500 shrink-0">
                        {h.repository}/{h.file_name}
                        {h.line_number ? `:${h.line_number}` : ''}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
