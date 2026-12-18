import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  Brain,
  Check,
  Edit3,
  GitCompareArrows,
  HelpCircle,
  ShieldCheck,
  X,
} from 'lucide-react';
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
import { FeedbackSummary, Review, ReviewFinding } from '../types';

export function ReviewResultsPage() {
  const { reviewId } = useParams<{ reviewId: string }>();
  const { hasPermission } = useAuth();
  const canSubmitFeedback = hasPermission('reviews:submit');
  const canVerifyFeedback = hasPermission('reviews:feedback_verify');
  const canManageTeamDna = hasPermission('team_dna:manage');
  const [review, setReview] = useState<Review | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [activeFindingId, setActiveFindingId] = useState<string | null>(null);
  const [decision, setDecision] = useState<'accepted' | 'rejected' | 'corrected' | 'confirmation_requested'>('accepted');
  const [reason, setReason] = useState('');
  const [correctedContent, setCorrectedContent] = useState('');
  const [markVerified, setMarkVerified] = useState(false);
  const [promoteConvention, setPromoteConvention] = useState(false);
  const [submittingFb, setSubmittingFb] = useState(false);
  const [fbBanner, setFbBanner] = useState<{ tone: 'success' | 'warning'; msg: string } | null>(null);

  const loadReview = useCallback(async () => {
    if (!reviewId) return;
    setLoading(true);
    setError('');
    try {
      const data = await apiRequest<Review>(`/reviews/${reviewId}`);
      setReview(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load review');
    } finally {
      setLoading(false);
    }
  }, [reviewId]);

  useEffect(() => {
    loadReview();
  }, [loadReview]);

  const openFeedback = (
    finding: ReviewFinding,
    mode: 'accepted' | 'rejected' | 'corrected' | 'confirmation_requested'
  ) => {
    setActiveFindingId(finding.id);
    setDecision(mode);
    setReason('');
    setCorrectedContent(finding.suggested_fix || '');
    setMarkVerified(mode === 'accepted' && canVerifyFeedback);
    setPromoteConvention(false);
  };

  const submitFeedback = async (findingId: string) => {
    setSubmittingFb(true);
    setFbBanner(null);
    try {
      const res = await apiRequest<FeedbackSummary>('/feedback', {
        method: 'POST',
        body: JSON.stringify({
          finding_id: findingId,
          decision,
          reason: reason.trim() || null,
          corrected_content: decision === 'corrected' ? correctedContent.trim() : null,
          mark_verified: markVerified,
          request_confirmation: decision === 'confirmation_requested',
          promote_to_convention: promoteConvention,
        }),
      });
      setActiveFindingId(null);
      if (res.memory_retained) {
        setFbBanner({
          tone: 'success',
          msg: `Feedback recorded in PostgreSQL and retained in Hindsight (${res.memory_reference || 'ok'}).`,
        });
      } else {
        setFbBanner({
          tone: 'warning',
          msg: res.memory_warning || 'Feedback recorded in PostgreSQL; Hindsight retain did not complete.',
        });
      }
      await loadReview();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to submit feedback');
    } finally {
      setSubmittingFb(false);
    }
  };

  if (loading) return <LoadingState label="Loading review findings and memory references..." />;
  if (error) return <StatusBanner tone="error" title="Error" message={error} />;
  if (!review) {
    return (
      <EmptyState
        icon={ShieldCheck}
        title="Review not found"
        description="The requested review could not be located in your workspaces."
      />
    );
  }

  return (
    <div>
      <PageHeader
        title={`Review: ${review.file_name}`}
        subtitle={`Status: ${review.review_status} · Memory: ${review.memory_status} · LLM: ${review.llm_status} · Latency: ${review.latency_ms ?? 0} ms`}
        actions={
          <Link
            to={`/replay-lab?reviewId=${review.id}`}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium"
          >
            <GitCompareArrows className="w-4 h-4" /> Compare in Replay Lab
          </Link>
        }
      />

      <div className="space-y-4 mb-6">
        {review.memory_warning && (
          <StatusBanner tone="warning" title="Service Notice" message={review.memory_warning} />
        )}
        {fbBanner && (
          <StatusBanner
            tone={fbBanner.tone}
            title={fbBanner.tone === 'success' ? 'Memory Retained' : 'Feedback Saved'}
            message={fbBanner.msg}
          />
        )}
        {review.summary && (
          <Card className="p-4">
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-1">
              Review Summary
            </div>
            <p className="text-sm text-slate-200">{review.summary}</p>
          </Card>
        )}
      </div>

      {/* Recalled Hindsight Memories */}
      <Card className="p-5 mb-6">
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-2">
            <Brain className="w-4 h-4 text-violet-400" />
            <h2 className="text-sm font-semibold text-slate-200">
              Retrieved Hindsight Memories ({review.recalled_memories?.length || 0})
            </h2>
          </div>
          <span className="text-[11px] font-mono text-slate-400">
            memory_status={review.memory_status}
          </span>
        </div>
        {!review.recalled_memories || review.recalled_memories.length === 0 ? (
          <p className="text-xs text-slate-500">
            No Hindsight memories were attached to this review. Accept or correct findings below to build persistent team memory.
          </p>
        ) : (
          <div className="space-y-2.5">
            {review.recalled_memories.map((mem, idx) => (
              <div
                key={mem.id || idx}
                className="p-3 rounded-lg bg-[#090d16] border border-slate-800 text-xs"
              >
                <div className="flex items-center justify-between gap-2 mb-1">
                  <span className="px-1.5 py-0.5 rounded bg-violet-500/15 text-violet-300 font-mono text-[10px]">
                    {mem.type || 'experience'}
                  </span>
                  {mem.tags && mem.tags.length > 0 && (
                    <span className="text-[10px] text-slate-500 font-mono">
                      {mem.tags.join(', ')}
                    </span>
                  )}
                </div>
                <p className="text-slate-300">{mem.text}</p>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Findings List */}
      <div className="space-y-4">
        <h2 className="text-base font-semibold text-slate-100">
          Findings ({review.findings.length})
        </h2>

        {review.findings.length === 0 ? (
          <EmptyState
            icon={ShieldCheck}
            title="No findings reported"
            description="Ruff, Bandit, and the review pipeline detected no issues for this submission."
          />
        ) : (
          review.findings.map((finding) => (
            <Card key={finding.id} className="p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2 mb-1.5">
                    <SeverityBadge severity={finding.severity} />
                    <SourceTypeBadge sourceType={finding.source_type} />
                    <span className="text-xs px-2 py-0.5 rounded bg-slate-800 text-slate-300 capitalize">
                      {finding.category.replace('_', ' ')}
                    </span>
                    <span className="text-xs font-mono text-slate-400">
                      {finding.file_name}
                      {finding.line_number ? `:${finding.line_number}` : ''}
                    </span>
                  </div>
                  <h3 className="text-base font-semibold text-white">{finding.title}</h3>
                </div>
                <div className="text-right">
                  <div className="text-xs font-mono text-slate-300">
                    Est. Confidence: {Math.round(finding.confidence * 100)}%
                  </div>
                  <div className="text-[10px] text-slate-500">{finding.confidence_note}</div>
                </div>
              </div>

              <p className="text-sm text-slate-300 mt-3 leading-relaxed">{finding.explanation}</p>

              {finding.suggested_fix && (
                <div className="mt-3 p-3 rounded-lg bg-[#090d16] border border-slate-800">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400 mb-1">
                    Suggested Fix
                  </div>
                  <pre className="text-xs font-mono text-slate-200 whitespace-pre-wrap">
                    {finding.suggested_fix}
                  </pre>
                </div>
              )}

              <div className="mt-3 grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
                <div className="p-2.5 rounded-lg bg-slate-900/70 border border-slate-800">
                  <span className="text-slate-400 block mb-0.5">Static-Analysis Evidence</span>
                  <span className="font-mono text-slate-200">
                    {finding.evidence || 'None (AI/Memory recommendation)'}
                  </span>
                </div>
                <div className="p-2.5 rounded-lg bg-slate-900/70 border border-slate-800">
                  <span className="text-slate-400 block mb-0.5">Relevant Team Convention</span>
                  <span className="text-slate-200">
                    {finding.relevant_convention || 'General engineering guidance'}
                  </span>
                </div>
                <div className="p-2.5 rounded-lg bg-slate-900/70 border border-slate-800">
                  <span className="text-slate-400 block mb-0.5">Hindsight Memory Reference</span>
                  <span className="text-violet-300">
                    {finding.memory_reference || 'No specific prior memory cited'}
                  </span>
                </div>
              </div>

              {/* Existing Feedback Badges */}
              {finding.feedback_entries.length > 0 && (
                <div className="mt-3 pt-3 border-t border-slate-800/80 space-y-1.5">
                  {finding.feedback_entries.map((fb) => (
                    <div
                      key={fb.id}
                      className="flex flex-wrap items-center gap-2 text-xs text-slate-300 bg-slate-900/60 px-3 py-1.5 rounded-lg"
                    >
                      <span className="font-semibold uppercase text-indigo-300">{fb.decision}</span>
                      {fb.is_verified && (
                        <span className="px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-300 text-[10px]">
                          Verified
                        </span>
                      )}
                      {fb.confirmation_requested && (
                        <span className="px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-300 text-[10px]">
                          Confirmation Requested
                        </span>
                      )}
                      {fb.reason && <span className="text-slate-400">— {fb.reason}</span>}
                    </div>
                  ))}
                </div>
              )}

              {/* Feedback Action Buttons */}
              {canSubmitFeedback && (
                <div className="mt-4 pt-3 border-t border-slate-800/80 flex flex-wrap gap-2">
                  <button
                    onClick={() => openFeedback(finding, 'accepted')}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600/15 hover:bg-emerald-600/25 border border-emerald-500/30 text-emerald-300 text-xs font-medium"
                  >
                    <Check className="w-3.5 h-3.5" /> Accept & Retain
                  </button>
                  <button
                    onClick={() => openFeedback(finding, 'rejected')}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-rose-600/15 hover:bg-rose-600/25 border border-rose-500/30 text-rose-300 text-xs font-medium"
                  >
                    <X className="w-3.5 h-3.5" /> Reject with Reason
                  </button>
                  <button
                    onClick={() => openFeedback(finding, 'corrected')}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-600/15 hover:bg-indigo-600/25 border border-indigo-500/30 text-indigo-300 text-xs font-medium"
                  >
                    <Edit3 className="w-3.5 h-3.5" /> Correct Guidance
                  </button>
                  <button
                    onClick={() => openFeedback(finding, 'confirmation_requested')}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-amber-600/15 hover:bg-amber-600/25 border border-amber-500/30 text-amber-300 text-xs font-medium"
                  >
                    <HelpCircle className="w-3.5 h-3.5" /> Request Reviewer Confirmation
                  </button>
                </div>
              )}

              {/* Inline Feedback Form */}
              {canSubmitFeedback && activeFindingId === finding.id && (
                <div className="mt-4 p-4 rounded-xl bg-[#090d16] border border-slate-700 space-y-3">
                  <div className="text-xs font-semibold text-slate-200 uppercase">
                    Submit Feedback: {decision.replace('_', ' ')}
                  </div>
                  <div>
                    <label className="block text-xs text-slate-400 mb-1">
                      Explanation / Engineering Reason
                    </label>
                    <textarea
                      rows={2}
                      value={reason}
                      onChange={(e) => setReason(e.target.value)}
                      placeholder="Explain why this recommendation was accepted, rejected, or corrected..."
                      className="w-full bg-[#0f1623] border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-100"
                    />
                  </div>
                  {decision === 'corrected' && (
                    <div>
                      <label className="block text-xs text-slate-400 mb-1">
                        Corrected Team Recommendation
                      </label>
                      <textarea
                        rows={3}
                        value={correctedContent}
                        onChange={(e) => setCorrectedContent(e.target.value)}
                        className="w-full bg-[#0f1623] border border-slate-700 rounded-lg px-3 py-2 text-xs font-mono text-slate-100"
                      />
                    </div>
                  )}
                  <div className="flex flex-wrap items-center gap-4 text-xs text-slate-300">
                    {canVerifyFeedback && (
                      <label className="inline-flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={markVerified}
                          onChange={(e) => setMarkVerified(e.target.checked)}
                        />
                        Mark as verified (Team Lead / Admin)
                      </label>
                    )}
                    {canManageTeamDna && (decision === 'accepted' || decision === 'corrected') && (
                      <label className="inline-flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={promoteConvention}
                          onChange={(e) => setPromoteConvention(e.target.checked)}
                        />
                        Promote to Team DNA Convention
                      </label>
                    )}
                  </div>
                  <div className="flex justify-end gap-2">
                    <button
                      onClick={() => setActiveFindingId(null)}
                      className="px-3 py-1.5 rounded-lg text-xs text-slate-400 hover:bg-slate-800"
                    >
                      Cancel
                    </button>
                    <button
                      onClick={() => submitFeedback(finding.id)}
                      disabled={submittingFb}
                      className="px-4 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium disabled:opacity-50"
                    >
                      {submittingFb ? 'Retaining to Hindsight...' : 'Save & Retain Memory'}
                    </button>
                  </div>
                </div>
              )}
            </Card>
          ))
        )}
      </div>
    </div>
  );
}
