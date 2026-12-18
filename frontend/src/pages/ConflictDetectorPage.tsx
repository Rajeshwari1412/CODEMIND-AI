import { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, ShieldAlert, Sparkles } from 'lucide-react';
import { Card, EmptyState, LoadingState, PageHeader, StatusBanner } from '../components/ui';
import { useAuth } from '../hooks/useAuth';
import { apiRequest } from '../services/api';

interface ConflictDecision {
  id: string;
  title: string;
  status: string;
  source: string;
  date: string;
}

interface ConventionConflict {
  id: string;
  conflict_type: string;
  severity: string;
  summary: string;
  requires_human_confirmation: boolean;
  suggested_resolution: string;
  left_decision: ConflictDecision;
  right_decision: ConflictDecision | null;
}

export function ConflictDetectorPage() {
  const { activeWorkspace, hasPermission } = useAuth();
  const canManageTeamDna = hasPermission('team_dna:manage');
  const [conflicts, setConflicts] = useState<ConventionConflict[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const loadConflicts = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError('');
    try {
      const data = await apiRequest<{ conflicts: ConventionConflict[] }>(
        `/team-dna/conflicts?workspace_id=${activeWorkspace.id}`
      );
      setConflicts(data.conflicts || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to detect conflicts');
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace]);

  useEffect(() => {
    loadConflicts();
  }, [loadConflicts]);

  const handleSupersede = async (conventionId: string, title: string) => {
    setError('');
    setNotice('');
    try {
      await apiRequest(`/team-dna/conventions/${conventionId}`, {
        method: 'PATCH',
        body: JSON.stringify({
          status: 'superseded',
          change_reason: 'Resolved via Convention Conflict Detector with human confirmation',
        }),
      });
      setNotice(`Marked '${title}' as superseded with human confirmation.`);
      await loadConflicts();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Resolution requires Reviewer/Admin permission');
    }
  };

  if (!activeWorkspace) {
    return (
      <EmptyState
        icon={Sparkles}
        title="No workspace selected"
        description="Select a workspace to scan for convention conflicts."
      />
    );
  }

  return (
    <div>
      <PageHeader
        title="Convention Conflict Detector"
        subtitle="Detects contradictory rules, superseded conventions, and outdated code patterns — requires authorized human confirmation before altering established rules"
      />

      {error && (
        <div className="mb-4">
          <StatusBanner tone="error" title="Error" message={error} />
        </div>
      )}
      {notice && (
        <div className="mb-4">
          <StatusBanner tone="success" title="Conflict Resolved" message={notice} />
        </div>
      )}
      {loading && <LoadingState />}

      {!loading && conflicts.length === 0 && (
        <EmptyState
          icon={CheckCircle2}
          title="No Convention Conflicts Detected"
          description="All active rules in Team DNA are currently consistent with no contradictory directives."
        />
      )}

      {!loading && conflicts.length > 0 && (
        <div className="space-y-4">
          {conflicts.map((c) => (
            <Card key={c.id} className="p-5">
              <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                <div className="flex items-center gap-2">
                  <ShieldAlert className="w-4 h-4 text-amber-400" />
                  <span className="text-xs font-mono uppercase text-amber-300">
                    {c.conflict_type.replace('_', ' ')}
                  </span>
                </div>
                {c.requires_human_confirmation && (
                  <span className="text-[11px] px-2 py-0.5 rounded bg-indigo-500/15 text-indigo-300 border border-indigo-500/30">
                    Human Confirmation Required
                  </span>
                )}
              </div>
              <h3 className="text-sm font-semibold text-white mb-3">{c.summary}</h3>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mb-3 text-xs">
                <div className="p-3 rounded-lg bg-[#090d16] border border-slate-800">
                  <div className="font-semibold text-slate-200">{c.left_decision.title}</div>
                  <div className="text-slate-400 mt-1">
                    Status: {c.left_decision.status} · Source: {c.left_decision.source}
                  </div>
                  <div className="text-[11px] text-slate-500 mt-0.5">
                    {new Date(c.left_decision.date).toLocaleString()}
                  </div>
                  {canManageTeamDna && c.conflict_type === 'contradictory_rules' && (
                    <button
                      onClick={() => handleSupersede(c.left_decision.id, c.left_decision.title)}
                      className="mt-2 px-2.5 py-1 rounded bg-amber-600/20 text-amber-300 hover:bg-amber-600/30 text-[11px]"
                    >
                      Confirm & Supersede This Rule
                    </button>
                  )}
                </div>

                {c.right_decision && (
                  <div className="p-3 rounded-lg bg-[#090d16] border border-slate-800">
                    <div className="font-semibold text-slate-200">{c.right_decision.title}</div>
                    <div className="text-slate-400 mt-1">
                      Status: {c.right_decision.status} · Source: {c.right_decision.source}
                    </div>
                    <div className="text-[11px] text-slate-500 mt-0.5">
                      {new Date(c.right_decision.date).toLocaleString()}
                    </div>
                    {canManageTeamDna && c.conflict_type === 'contradictory_rules' && (
                      <button
                        onClick={() =>
                          handleSupersede(c.right_decision!.id, c.right_decision!.title)
                        }
                        className="mt-2 px-2.5 py-1 rounded bg-amber-600/20 text-amber-300 hover:bg-amber-600/30 text-[11px]"
                      >
                        Confirm & Supersede This Rule
                      </button>
                    )}
                  </div>
                )}
              </div>

              <div className="text-xs text-slate-300 bg-slate-900/70 p-2.5 rounded-lg border border-slate-800">
                <span className="font-semibold text-indigo-300">Suggested Resolution: </span>
                {c.suggested_resolution}
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
