import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  Brain,
  CheckCircle2,
  Code2,
  Dna,
  GitCompareArrows,
  Layers,
} from 'lucide-react';
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Card, EmptyState, LoadingState, PageHeader, StatusBanner } from '../components/ui';
import { useAuth } from '../hooks/useAuth';
import { apiRequest } from '../services/api';
import { AnalyticsOverview } from '../types';

export function DashboardPage() {
  const { activeWorkspace, hasPermission } = useAuth();
  const canSubmitReview = hasPermission('reviews:submit');
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError('');
    apiRequest<AnalyticsOverview>(`/analytics/overview?workspace_id=${activeWorkspace.id}`)
      .then(setOverview)
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load dashboard'))
      .finally(() => setLoading(false));
  }, [activeWorkspace]);

  if (!activeWorkspace) {
    return (
      <EmptyState
        icon={Layers}
        title="No workspace selected"
        description="Create your first engineering workspace in the sidebar to provision an isolated Hindsight memory bank."
      />
    );
  }

  return (
    <div>
      <PageHeader
        title="Workspace Dashboard"
        subtitle={`Live metrics from PostgreSQL & Hindsight for ${activeWorkspace.name}`}
        actions={
          <>
            {canSubmitReview && (
              <Link
                to="/review"
                className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium"
              >
                <Code2 className="w-4 h-4" /> New Code Review
              </Link>
            )}
            <Link
              to="/replay-lab"
              className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 text-xs font-medium"
            >
              <GitCompareArrows className="w-4 h-4" /> Memory Replay Lab
            </Link>
          </>
        }
      />

      {error && <StatusBanner tone="error" title="Error loading overview" message={error} />}
      {loading && <LoadingState />}

      {overview && !loading && (
        <div className="space-y-6">
          {/* KPI Grid */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {[
              {
                label: 'Total Reviews',
                value: overview.total_reviews,
                sub: `${overview.total_repositories} repositories`,
                icon: Activity,
                color: 'text-indigo-400',
              },
              {
                label: 'Team Conventions',
                value: overview.team_conventions_count,
                sub: `${overview.total_conventions_all_statuses} total rules`,
                icon: Dna,
                color: 'text-violet-400',
              },
              {
                label: 'Accepted Feedback',
                value: overview.accepted_feedback_count,
                sub: `${overview.corrected_feedback_count} corrected, ${overview.rejected_feedback_count} rejected`,
                icon: CheckCircle2,
                color: 'text-emerald-400',
              },
              {
                label: 'Total Findings',
                value: overview.total_findings,
                sub: `${overview.memory_learning_activity.length} recent memory events`,
                icon: Brain,
                color: 'text-sky-400',
              },
            ].map((stat) => {
              const Icon = stat.icon;
              return (
                <Card key={stat.label} className="p-5">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-medium text-slate-400">{stat.label}</span>
                    <Icon className={`w-4 h-4 ${stat.color}`} />
                  </div>
                  <div className="text-2xl font-semibold text-white mt-2">{stat.value}</div>
                  <div className="text-xs text-slate-500 mt-1">{stat.sub}</div>
                </Card>
              );
            })}
          </div>

          {/* Charts Row */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <Card className="p-5">
              <h2 className="text-sm font-semibold text-slate-200 mb-4">Findings by Severity</h2>
              {overview.total_findings === 0 ? (
                <p className="text-xs text-slate-500 py-10 text-center">
                  Submit a code review to populate severity distribution.
                </p>
              ) : (
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={overview.findings_by_severity}>
                      <XAxis dataKey="severity" stroke="#94a3b8" fontSize={12} />
                      <YAxis stroke="#94a3b8" fontSize={12} allowDecimals={false} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: '#0f1623',
                          borderColor: '#334155',
                          color: '#e2e8f0',
                          fontSize: '12px',
                        }}
                      />
                      <Bar dataKey="count" fill="#6366f1" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Card>

            <Card className="p-5">
              <h2 className="text-sm font-semibold text-slate-200 mb-4">Recurring Issue Categories</h2>
              {overview.recurring_issues.length === 0 ? (
                <p className="text-xs text-slate-500 py-10 text-center">
                  No recurring categories recorded yet.
                </p>
              ) : (
                <div className="space-y-3">
                  {overview.recurring_issues.slice(0, 6).map((item) => {
                    const pct = Math.min(
                      100,
                      Math.round((item.count / Math.max(1, overview.total_findings)) * 100)
                    );
                    return (
                      <div key={item.category}>
                        <div className="flex justify-between text-xs mb-1">
                          <span className="text-slate-300 capitalize">
                            {item.category.replace('_', ' ')}
                          </span>
                          <span className="text-slate-400 font-mono">{item.count}</span>
                        </div>
                        <div className="h-2 rounded-full bg-slate-800 overflow-hidden">
                          <div
                            className="h-full bg-indigo-500 rounded-full"
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </Card>
          </div>

          {/* Recent Reviews & Memory Activity */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <Card className="p-5">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-sm font-semibold text-slate-200">Recent Reviews</h2>
                <Link to="/reviews" className="text-xs text-indigo-400 hover:text-indigo-300">
                  View all →
                </Link>
              </div>
              {overview.recent_reviews.length === 0 ? (
                <p className="text-xs text-slate-500 py-6 text-center">No reviews yet.</p>
              ) : (
                <div className="divide-y divide-slate-800/80">
                  {overview.recent_reviews.map((rev) => (
                    <Link
                      key={rev.id}
                      to={`/reviews/${rev.id}`}
                      className="py-3 flex items-center justify-between hover:bg-slate-800/30 px-2 rounded-lg transition-colors"
                    >
                      <div className="min-w-0">
                        <div className="text-xs font-medium text-slate-200 truncate">
                          {rev.repository_name} / {rev.file_name}
                          {rev.is_demo && (
                            <span className="ml-2 text-[10px] px-1.5 py-0.5 rounded bg-slate-800 text-slate-400 border border-slate-700">
                              DEMO
                            </span>
                          )}
                        </div>
                        <div className="text-[11px] text-slate-500 mt-0.5">
                          Memory: {rev.memory_status} · LLM: {rev.llm_status}
                        </div>
                      </div>
                      <span className="text-[11px] px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                        {rev.review_status}
                      </span>
                    </Link>
                  ))}
                </div>
              )}
            </Card>

            <Card className="p-5">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-sm font-semibold text-slate-200">Hindsight Memory Activity</h2>
                <Link to="/memory-explorer" className="text-xs text-indigo-400 hover:text-indigo-300">
                  Explorer →
                </Link>
              </div>
              {overview.memory_learning_activity.length === 0 ? (
                <p className="text-xs text-slate-500 py-6 text-center">
                  No Hindsight events recorded yet.
                </p>
              ) : (
                <div className="divide-y divide-slate-800/80 max-h-72 overflow-y-auto">
                  {overview.memory_learning_activity.map((ev) => (
                    <div key={ev.id} className="py-2.5 px-1">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-mono text-indigo-300 uppercase">{ev.event_type}</span>
                        <span
                          className={`px-1.5 py-0.5 rounded text-[10px] ${
                            ev.status === 'success'
                              ? 'bg-emerald-500/15 text-emerald-300'
                              : ev.status === 'skipped'
                              ? 'bg-amber-500/15 text-amber-300'
                              : 'bg-rose-500/15 text-rose-300'
                          }`}
                        >
                          {ev.status}
                        </span>
                      </div>
                      <div className="text-[11px] text-slate-400 mt-1 truncate">
                        {ev.error_message || ev.hindsight_reference || 'Completed'}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
