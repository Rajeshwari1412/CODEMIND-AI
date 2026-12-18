import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Activity, ArrowRight, Code2 } from 'lucide-react';
import { Card, EmptyState, LoadingState, PageHeader, StatusBanner } from '../components/ui';
import { useAuth } from '../hooks/useAuth';
import { apiRequest } from '../services/api';
import { ReviewListItem } from '../types';

export function ReviewHistoryPage() {
  const { activeWorkspace, hasPermission } = useAuth();
  const canSubmitReview = hasPermission('reviews:submit');
  const [reviews, setReviews] = useState<ReviewListItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError('');
    apiRequest<ReviewListItem[]>(`/reviews?workspace_id=${activeWorkspace.id}`)
      .then(setReviews)
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load reviews'))
      .finally(() => setLoading(false));
  }, [activeWorkspace]);

  if (!activeWorkspace) {
    return (
      <EmptyState
        icon={Activity}
        title="No workspace selected"
        description="Select a workspace to inspect review history."
      />
    );
  }

  return (
    <div>
      <PageHeader
        title="Code Review History"
        subtitle={`All submitted reviews inside ${activeWorkspace.name}`}
        actions={
          canSubmitReview ? (
            <Link
              to="/review"
              className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium"
            >
              <Code2 className="w-4 h-4" /> New Review
            </Link>
          ) : undefined
        }
      />

      {error && <StatusBanner tone="error" title="Error" message={error} />}
      {loading && <LoadingState />}

      {!loading && reviews.length === 0 && (
        <EmptyState
          icon={Activity}
          title="No reviews yet"
          description="Submit your first Python snippet, file, or Git diff to start building team review history."
        />
      )}

      {!loading && reviews.length > 0 && (
        <Card className="overflow-hidden">
          <div className="divide-y divide-slate-800/80">
            {reviews.map((r) => (
              <Link
                key={r.id}
                to={`/reviews/${r.id}`}
                className="p-4 flex items-center justify-between hover:bg-slate-800/30 transition-colors"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-medium text-slate-100 font-mono">{r.file_name}</span>
                    <span className="text-[11px] px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                      {r.submission_type}
                    </span>
                    {r.is_demo && (
                      <span className="text-[10px] px-1.5 py-0.5 rounded bg-indigo-500/15 text-indigo-300 border border-indigo-500/30">
                        DEMO DATA
                      </span>
                    )}
                  </div>
                  <div className="text-xs text-slate-400 mt-1">
                    {r.findings_count} finding(s) · Memory: {r.memory_status} · LLM: {r.llm_status} ·{' '}
                    {new Date(r.created_at).toLocaleString()}
                  </div>
                </div>
                <ArrowRight className="w-4 h-4 text-slate-500" />
              </Link>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
