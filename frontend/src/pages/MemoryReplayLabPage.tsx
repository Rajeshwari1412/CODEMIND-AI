import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import Editor from '@monaco-editor/react';
import { Brain, Code2, GitCompareArrows, Play, Sparkles } from 'lucide-react';
import {
  Card,
  EmptyState,
  LoadingState,
  PageHeader,
  SeverityBadge,
  SourceTypeBadge,
  StatusBanner,
} from '../components/ui';
import { useAuth } from '../hooks/useAuth';
import { apiRequest } from '../services/api';
import { ReplayComparison, Review, ReviewListItem } from '../types';

export function MemoryReplayLabPage() {
  const { activeWorkspace, hasPermission } = useAuth();
  const canRunReplay = hasPermission('replay:run');
  const [searchParams] = useSearchParams();
  const [reviews, setReviews] = useState<ReviewListItem[]>([]);
  const [selectedReviewId, setSelectedReviewId] = useState(searchParams.get('reviewId') || '');
  const [comparisons, setComparisons] = useState<ReplayComparison[]>([]);
  const [selectedComparisonIdx, setSelectedComparisonIdx] = useState(0);
  const [customCodeMode, setCustomCodeMode] = useState(false);
  const [customCode, setCustomCode] = useState('');
  const [customFileName, setCustomFileName] = useState('replay_sample.py');
  const [running, setRunning] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!activeWorkspace) return;
    apiRequest<ReviewListItem[]>(`/reviews?workspace_id=${activeWorkspace.id}`)
      .then((list) => {
        setReviews(list);
        if (!selectedReviewId && list.length > 0) {
          setSelectedReviewId(list[0].id);
        }
      })
      .catch(() => {});
  }, [activeWorkspace, selectedReviewId]);

  useEffect(() => {
    if (!selectedReviewId) return;
    setLoading(true);
    setSelectedComparisonIdx(0);
    Promise.all([
      apiRequest<ReplayComparison[]>(`/reviews/${selectedReviewId}/comparison`),
      apiRequest<Review>(`/reviews/${selectedReviewId}`),
    ])
      .then(([compList, revDetail]) => {
        setComparisons(compList);
        setCustomCode(revDetail.source_code || '');
        setCustomFileName(revDetail.file_name || 'replay_sample.py');
      })
      .catch(() => setComparisons([]))
      .finally(() => setLoading(false));
  }, [selectedReviewId]);

  const handleRunReplay = async () => {
    if (!selectedReviewId) return;
    setRunning(true);
    setError('');
    try {
      const bodyPayload = customCodeMode
        ? JSON.stringify({ code: customCode, file_name: customFileName })
        : undefined;
      const created = await apiRequest<ReplayComparison>(`/reviews/${selectedReviewId}/replay`, {
        method: 'POST',
        body: bodyPayload,
      });
      setComparisons((prev) => [created, ...prev]);
      setSelectedComparisonIdx(0);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Replay comparison failed');
    } finally {
      setRunning(false);
    }
  };

  if (!activeWorkspace) {
    return (
      <EmptyState
        icon={GitCompareArrows}
        title="No workspace selected"
        description="Select a workspace to launch Memory Replay Lab."
      />
    );
  }

  const latest = comparisons[selectedComparisonIdx] || null;

  return (
    <div>
      <PageHeader
        title="Memory Replay Lab"
        subtitle="Side-by-side comparison: Mode A (Without Memory) vs Mode B (With Hindsight Memory) using identical static analysis and LLM settings"
      />

      {error && (
        <div className="mb-5">
          <StatusBanner tone="error" title="Replay Error" message={error} />
        </div>
      )}

      {!canRunReplay && (
        <div className="mb-5">
          <StatusBanner
            tone="info"
            title="Read-Only Replay Viewer"
            message="You can inspect stored Mode A vs Mode B comparisons. Running new replays requires Developer, Team Lead, or Admin permission."
          />
        </div>
      )}

      <Card className="p-5 mb-6 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div className="flex-1">
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Select Review Submission to Replay
            </label>
            <select
              value={selectedReviewId}
              onChange={(e) => setSelectedReviewId(e.target.value)}
              className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100"
            >
              {reviews.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.file_name} ({r.findings_count} findings · {new Date(r.created_at).toLocaleDateString()})
                </option>
              ))}
            </select>
          </div>
          {canRunReplay && (
            <button
              onClick={handleRunReplay}
              disabled={running || !selectedReviewId}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium disabled:opacity-50 shrink-0"
            >
              <Play className="w-4 h-4" />
              {running ? 'Running Mode A & Mode B...' : 'Run Replay Comparison'}
            </button>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-800/80">
          {canRunReplay ? (
            <label className="inline-flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={customCodeMode}
                onChange={(e) => setCustomCodeMode(e.target.checked)}
              />
              <Code2 className="w-3.5 h-3.5 text-indigo-400" />
              <span>Edit / Test Custom Code Snippet in Replay</span>
            </label>
          ) : (
            <span className="text-xs text-slate-400">Stored comparison history</span>
          )}

          {comparisons.length > 1 && (
            <select
              value={selectedComparisonIdx}
              onChange={(e) => setSelectedComparisonIdx(Number(e.target.value))}
              className="bg-[#090d16] border border-slate-700 rounded-lg px-2.5 py-1 text-xs text-slate-300"
            >
              {comparisons.map((c, idx) => (
                <option key={c.id} value={idx}>
                  Run #{comparisons.length - idx} ({new Date(c.created_at).toLocaleString()})
                </option>
              ))}
            </select>
          )}
        </div>

        {canRunReplay && customCodeMode && (
          <div className="space-y-2">
            <input
              type="text"
              value={customFileName}
              onChange={(e) => setCustomFileName(e.target.value)}
              className="bg-[#090d16] border border-slate-700 rounded-lg px-3 py-1.5 text-xs font-mono text-slate-200"
            />
            <div className="h-56 border border-slate-800 rounded-lg overflow-hidden">
              <Editor
                height="100%"
                language="python"
                theme="vs-dark"
                value={customCode}
                onChange={(val) => setCustomCode(val || '')}
                options={{ minimap: { enabled: false }, fontSize: 12 }}
              />
            </div>
          </div>
        )}
      </Card>

      {loading && <LoadingState label="Loading comparison history..." />}

      {!loading && !latest && (
        <EmptyState
          icon={GitCompareArrows}
          title="No Replay Comparison Run Yet"
          description="Click 'Run Replay Comparison' above to execute Mode A (stateless) and Mode B (Hindsight memory-aware) side by side."
        />
      )}

      {latest && (
        <div className="space-y-6">
          {/* Diff Summary KPIs */}
          <div className="grid grid-cols-2 lg:grid-cols-6 gap-3">
            {[
              { label: 'Mode A Findings', value: latest.comparison_summary.baseline_findings_count },
              { label: 'Mode B Findings', value: latest.comparison_summary.memory_findings_count },
              { label: 'Added by Memory', value: latest.comparison_summary.recommendations_added_count },
              { label: 'Changed / Tailored', value: latest.comparison_summary.recommendations_changed_count },
              {
                label: 'Team-Aligned',
                value: latest.comparison_summary.team_aligned_recommendations_count,
              },
              { label: 'Memories Recalled', value: latest.comparison_summary.recalled_memories_count },
            ].map((m) => (
              <Card key={m.label} className="p-4">
                <div className="text-[11px] text-slate-400">{m.label}</div>
                <div className="text-xl font-semibold text-white mt-1">{m.value}</div>
              </Card>
            ))}
          </div>

          {/* Why Recommendations Changed */}
          {(latest.comparison_summary.recommendations_added.length > 0 ||
            latest.comparison_summary.recommendations_changed.length > 0 ||
            latest.comparison_summary.baseline_only.length > 0) && (
            <Card className="p-5">
              <div className="flex items-center gap-2 mb-3">
                <Sparkles className="w-4 h-4 text-violet-400" />
                <h2 className="text-sm font-semibold text-slate-100">
                  Measured Difference Analysis (Computed from Actual Outputs)
                </h2>
              </div>
              <div className="space-y-2.5">
                {latest.comparison_summary.recommendations_added.map((a, idx) => (
                  <div
                    key={`add-${idx}`}
                    className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/25 text-xs"
                  >
                    <div className="font-semibold text-emerald-300">+ ADDED IN MODE B: {a.title}</div>
                    <div className="text-slate-300 mt-1">{a.why_changed}</div>
                  </div>
                ))}
                {latest.comparison_summary.recommendations_changed.map((c, idx) => (
                  <div
                    key={`chg-${idx}`}
                    className="p-3 rounded-lg bg-violet-500/10 border border-violet-500/25 text-xs"
                  >
                    <div className="font-semibold text-violet-300">~ TAILORED IN MODE B: {c.title}</div>
                    <div className="text-slate-300 mt-1">{c.why_changed}</div>
                  </div>
                ))}
                {latest.comparison_summary.baseline_only.map((b, idx) => (
                  <div
                    key={`base-${idx}`}
                    className="p-3 rounded-lg bg-slate-800/60 border border-slate-700 text-xs"
                  >
                    <div className="font-semibold text-slate-300">MODE A ONLY: {b.title}</div>
                    <div className="text-slate-400 mt-0.5">Severity: {b.severity}</div>
                  </div>
                ))}
              </div>
            </Card>
          )}

          {/* Side-by-side Mode A vs Mode B */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            {/* Mode A */}
            <Card className="p-5">
              <div className="flex items-center justify-between pb-3 mb-4 border-b border-slate-800">
                <div>
                  <span className="text-[11px] font-mono uppercase text-slate-400">Mode A</span>
                  <h3 className="text-base font-semibold text-slate-100">Without Memory (Baseline)</h3>
                </div>
                <span className="text-xs font-mono text-slate-400">
                  {latest.baseline_result.latency_ms} ms
                </span>
              </div>
              {latest.baseline_result.warning && (
                <div className="mb-3">
                  <StatusBanner
                    tone="warning"
                    title="Baseline Notice"
                    message={latest.baseline_result.warning}
                  />
                </div>
              )}
              <p className="text-xs text-slate-300 mb-4">{latest.baseline_result.summary}</p>
              <div className="space-y-3">
                {latest.baseline_result.findings.map((f, i) => (
                  <div key={i} className="p-3.5 rounded-lg bg-[#090d16] border border-slate-800">
                    <div className="flex items-center gap-2 mb-1.5">
                      <SeverityBadge severity={f.severity} />
                      <SourceTypeBadge sourceType={f.source_type} />
                    </div>
                    <div className="text-sm font-medium text-white">{f.title}</div>
                    <p className="text-xs text-slate-400 mt-1">{f.explanation}</p>
                  </div>
                ))}
              </div>
            </Card>

            {/* Mode B */}
            <Card className="p-5 border-indigo-500/40">
              <div className="flex items-center justify-between pb-3 mb-4 border-b border-slate-800">
                <div>
                  <span className="text-[11px] font-mono uppercase text-violet-400">Mode B</span>
                  <h3 className="text-base font-semibold text-white">With Hindsight Memory</h3>
                </div>
                <span className="text-xs font-mono text-indigo-300">
                  {latest.memory_result.latency_ms} ms
                </span>
              </div>
              {latest.memory_result.memory_warning && (
                <div className="mb-3">
                  <StatusBanner
                    tone="warning"
                    title="Memory Notice"
                    message={latest.memory_result.memory_warning}
                  />
                </div>
              )}
              <p className="text-xs text-slate-300 mb-3">{latest.memory_result.summary}</p>

              <div className="mb-4 p-3 rounded-lg bg-violet-500/5 border border-violet-500/20">
                <div className="flex items-center gap-1.5 text-[11px] font-semibold text-violet-300 mb-1.5">
                  <Brain className="w-3.5 h-3.5" />
                  Historical Memories Retrieved ({latest.memory_result.recalled_memories.length})
                </div>
                {latest.memory_result.recalled_memories.length === 0 ? (
                  <div className="text-[11px] text-slate-500">
                    0 Hindsight items recalled ({latest.memory_result.active_conventions_used.length} active Team DNA conventions applied).
                  </div>
                ) : (
                  <ul className="space-y-1 text-[11px] text-slate-300 list-disc list-inside max-h-40 overflow-y-auto">
                    {latest.memory_result.recalled_memories.map((m, idx) => (
                      <li key={idx}>{m.text}</li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="space-y-3">
                {latest.memory_result.findings.map((f, i) => (
                  <div key={i} className="p-3.5 rounded-lg bg-[#090d16] border border-slate-800">
                    <div className="flex flex-wrap items-center gap-2 mb-1.5">
                      <SeverityBadge severity={f.severity} />
                      <SourceTypeBadge sourceType={f.source_type} />
                    </div>
                    <div className="text-sm font-medium text-white">{f.title}</div>
                    <p className="text-xs text-slate-400 mt-1">{f.explanation}</p>
                    {f.relevant_convention && (
                      <div className="mt-2 text-[11px] text-violet-300">
                        Convention: {f.relevant_convention}
                      </div>
                    )}
                    {f.memory_reference && (
                      <div className="mt-1 text-[11px] text-indigo-300">
                        Memory: {f.memory_reference}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
