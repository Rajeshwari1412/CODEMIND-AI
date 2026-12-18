import React, { useCallback, useEffect, useState } from 'react';
import {
  Archive,
  CheckCircle2,
  Dna,
  Edit3,
  History,
  Plus,
  RefreshCw,
  ThumbsDown,
  ThumbsUp,
} from 'lucide-react';
import { Card, EmptyState, LoadingState, PageHeader, StatusBanner } from '../components/ui';
import { useAuth } from '../hooks/useAuth';
import { apiRequest } from '../services/api';
import { Repository, TeamConvention } from '../types';

interface FeedbackLesson {
  feedback_id: string;
  finding_id: string;
  review_id: string;
  repository_name: string;
  file_name: string;
  title: string;
  category: string;
  severity: string;
  decision: string;
  reason?: string | null;
  corrected_content?: string | null;
  is_verified: boolean;
  created_at: string;
}

export function TeamDnaPage() {
  const { activeWorkspace, hasPermission } = useAuth();
  const canManageTeamDna = hasPermission('team_dna:manage');
  const [conventions, setConventions] = useState<TeamConvention[]>([]);
  const [repos, setRepos] = useState<Repository[]>([]);
  const [acceptedLessons, setAcceptedLessons] = useState<FeedbackLesson[]>([]);
  const [rejectedLessons, setRejectedLessons] = useState<FeedbackLesson[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  // Filters: Repository, Language, Topic, Date, Status
  const [repoFilter, setRepoFilter] = useState('');
  const [languageFilter, setLanguageFilter] = useState('');
  const [topicFilter, setTopicFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [dateFromFilter, setDateFromFilter] = useState('');

  // Create form
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [topic, setTopic] = useState('security');
  const [language, setLanguage] = useState('python');
  const [targetRepoId, setTargetRepoId] = useState('');
  const [creating, setCreating] = useState(false);

  // Edit form
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState('');
  const [editDescription, setEditDescription] = useState('');
  const [editReason, setEditReason] = useState('');

  const loadData = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError('');
    try {
      const params = new URLSearchParams({ workspace_id: activeWorkspace.id });
      if (repoFilter) params.set('repository_id', repoFilter);
      if (languageFilter) params.set('language', languageFilter);
      if (topicFilter) params.set('topic', topicFilter);
      if (statusFilter) params.set('status', statusFilter);
      if (dateFromFilter) params.set('date_from', new Date(dateFromFilter).toISOString());

      const lessonParams = new URLSearchParams({ workspace_id: activeWorkspace.id });
      if (repoFilter) lessonParams.set('repository_id', repoFilter);

      const [convData, repoList, lessonsData] = await Promise.all([
        apiRequest<TeamConvention[]>(`/team-dna?${params.toString()}`),
        apiRequest<Repository[]>(`/repositories?workspace_id=${activeWorkspace.id}`),
        apiRequest<{
          accepted_lessons: FeedbackLesson[];
          rejected_recommendations: FeedbackLesson[];
        }>(`/team-dna/lessons?${lessonParams.toString()}`),
      ]);

      setConventions(convData);
      setRepos(repoList);
      setAcceptedLessons(lessonsData.accepted_lessons || []);
      setRejectedLessons(lessonsData.rejected_recommendations || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load Team DNA');
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace, repoFilter, languageFilter, topicFilter, statusFilter, dateFromFilter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace) return;
    setCreating(true);
    setError('');
    try {
      await apiRequest('/team-dna/conventions', {
        method: 'POST',
        body: JSON.stringify({
          workspace_id: activeWorkspace.id,
          repository_id: targetRepoId || null,
          title,
          description,
          topic,
          language,
          status: 'active',
        }),
      });
      setTitle('');
      setDescription('');
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create convention');
    } finally {
      setCreating(false);
    }
  };

  const updateStatus = async (id: string, status: string, change_reason: string) => {
    setError('');
    try {
      await apiRequest(`/team-dna/conventions/${id}`, {
        method: 'PATCH',
        body: JSON.stringify({ status, change_reason }),
      });
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update convention');
    }
  };

  const startEdit = (conv: TeamConvention) => {
    setEditingId(conv.id);
    setEditTitle(conv.title);
    setEditDescription(conv.description);
    setEditReason('');
  };

  const handleSaveEdit = async (id: string) => {
    setError('');
    try {
      await apiRequest(`/team-dna/conventions/${id}`, {
        method: 'PATCH',
        body: JSON.stringify({
          title: editTitle.trim(),
          description: editDescription.trim(),
          change_reason: editReason.trim() || 'Updated rule wording in Team DNA',
        }),
      });
      setEditingId(null);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save convention update');
    }
  };

  if (!activeWorkspace) {
    return (
      <EmptyState
        icon={Dna}
        title="No workspace selected"
        description="Select a workspace to explore Team DNA conventions."
      />
    );
  }

  return (
    <div>
      <PageHeader
        title="Team DNA"
        subtitle="Workspace coding conventions, architecture decisions, accepted lessons, rejected suggestions, and versioned governance"
      />

      {error && (
        <div className="mb-5">
          <StatusBanner tone="error" title="Team DNA Error" message={error} />
        </div>
      )}

      {/* Add Convention */}
      {canManageTeamDna ? (
        <Card className="p-5 mb-6">
          <h2 className="text-sm font-semibold text-slate-200 mb-3">
            Add Convention / Architecture Decision
          </h2>
          <form onSubmit={handleCreate} className="space-y-3">
            <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
              <input
                type="text"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Convention title (e.g. Always use parameterized SQL)"
                className="md:col-span-2 bg-[#090d16] border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100"
              />
              <select
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                className="bg-[#090d16] border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100"
              >
                <option value="security">Security</option>
                <option value="architecture">Architecture</option>
                <option value="error_handling">Error Handling</option>
                <option value="maintainability">Maintainability</option>
                <option value="team_conventions">Team Conventions</option>
                <option value="performance">Performance</option>
                <option value="code_quality">Code Quality</option>
              </select>
              <select
                value={targetRepoId}
                onChange={(e) => setTargetRepoId(e.target.value)}
                className="bg-[#090d16] border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100"
              >
                <option value="">Workspace-wide</option>
                {repos.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="flex flex-col sm:flex-row gap-3">
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className="bg-[#090d16] border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100"
              >
                <option value="python">Python</option>
                <option value="typescript">TypeScript</option>
              </select>
              <input
                type="text"
                required
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Rule details, implementation preference, and rationale..."
                className="flex-1 bg-[#090d16] border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100"
              />
              <button
                type="submit"
                disabled={creating}
                className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium disabled:opacity-50"
              >
                <Plus className="w-4 h-4" />
                {creating ? 'Saving...' : 'Add & Retain Convention'}
              </button>
            </div>
          </form>
        </Card>
      ) : (
        <div className="mb-6">
          <StatusBanner
            tone="info"
            title="Read-Only Team DNA"
            message="You can browse and filter team conventions and lessons. Creating, approving, or superseding rules requires Team Lead or Admin access."
          />
        </div>
      )}

      {/* Filters: Repository, Language, Topic, Status, Date */}
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 mb-5">
        <select
          value={repoFilter}
          onChange={(e) => setRepoFilter(e.target.value)}
          className="bg-[#0f1623] border border-slate-800 rounded-lg px-3 py-1.5 text-xs text-slate-200"
        >
          <option value="">All Repositories</option>
          {repos.map((r) => (
            <option key={r.id} value={r.id}>
              {r.name}
            </option>
          ))}
        </select>
        <select
          value={languageFilter}
          onChange={(e) => setLanguageFilter(e.target.value)}
          className="bg-[#0f1623] border border-slate-800 rounded-lg px-3 py-1.5 text-xs text-slate-200"
        >
          <option value="">All Languages</option>
          <option value="python">Python</option>
          <option value="typescript">TypeScript</option>
        </select>
        <select
          value={topicFilter}
          onChange={(e) => setTopicFilter(e.target.value)}
          className="bg-[#0f1623] border border-slate-800 rounded-lg px-3 py-1.5 text-xs text-slate-200"
        >
          <option value="">All Topics</option>
          <option value="security">Security</option>
          <option value="architecture">Architecture</option>
          <option value="error_handling">Error Handling</option>
          <option value="maintainability">Maintainability</option>
          <option value="team_conventions">Team Conventions</option>
          <option value="performance">Performance</option>
          <option value="code_quality">Code Quality</option>
        </select>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="bg-[#0f1623] border border-slate-800 rounded-lg px-3 py-1.5 text-xs text-slate-200"
        >
          <option value="">All Statuses</option>
          <option value="active">Active (Verified)</option>
          <option value="proposed">Proposed</option>
          <option value="superseded">Superseded</option>
          <option value="archived">Archived</option>
        </select>
        <input
          type="date"
          value={dateFromFilter}
          onChange={(e) => setDateFromFilter(e.target.value)}
          aria-label="Updated since date"
          className="bg-[#0f1623] border border-slate-800 rounded-lg px-3 py-1.5 text-xs text-slate-200"
        />
      </div>

      {loading ? (
        <LoadingState />
      ) : (
        <div className="space-y-6">
          {/* Conventions List */}
          {conventions.length === 0 ? (
            <EmptyState
              icon={Dna}
              title="No Matching Team Conventions"
              description="Adjust your filters or add a convention above to grow your team's DNA."
            />
          ) : (
            <div className="space-y-4">
              {conventions.map((conv) => (
                <Card key={conv.id} className="p-5">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2 mb-1">
                        <span
                          className={`text-[11px] px-2 py-0.5 rounded uppercase font-medium ${
                            conv.status === 'active'
                              ? 'bg-emerald-500/15 text-emerald-300'
                              : conv.status === 'proposed'
                              ? 'bg-amber-500/15 text-amber-300'
                              : 'bg-slate-700 text-slate-300'
                          }`}
                        >
                          {conv.status}
                        </span>
                        <span className="text-[11px] px-2 py-0.5 rounded bg-slate-800 text-slate-300 capitalize">
                          {conv.topic.replace('_', ' ')}
                        </span>
                        <span className="text-[11px] px-2 py-0.5 rounded bg-slate-900 text-slate-400 uppercase font-mono">
                          {conv.language}
                        </span>
                        <span className="text-[11px] font-mono text-slate-500">
                          source: {conv.source}
                        </span>
                        {conv.is_demo && (
                          <span className="text-[10px] px-1.5 py-0.5 rounded bg-indigo-500/15 text-indigo-300">
                            DEMO
                          </span>
                        )}
                      </div>
                      <h3 className="text-base font-semibold text-white">{conv.title}</h3>
                    </div>

                    {canManageTeamDna && (
                      <div className="flex flex-wrap items-center gap-2">
                        <button
                          onClick={() => startEdit(conv)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-slate-800 text-slate-200 text-xs hover:bg-slate-700"
                        >
                          <Edit3 className="w-3.5 h-3.5" /> Update
                        </button>
                        {conv.status !== 'active' && (
                          <button
                            onClick={() => updateStatus(conv.id, 'active', 'Approved by authorized member')}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-emerald-600/20 text-emerald-300 text-xs hover:bg-emerald-600/30"
                          >
                            <CheckCircle2 className="w-3.5 h-3.5" /> Approve
                          </button>
                        )}
                        {conv.status === 'active' && (
                          <button
                            onClick={() =>
                              updateStatus(conv.id, 'superseded', 'Superseded by newer team rule')
                            }
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-amber-600/20 text-amber-300 text-xs hover:bg-amber-600/30"
                          >
                            <RefreshCw className="w-3.5 h-3.5" /> Supersede
                          </button>
                        )}
                        {conv.status !== 'archived' && (
                          <button
                            onClick={() => updateStatus(conv.id, 'archived', 'Archived from active Team DNA')}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-slate-800 text-slate-300 text-xs hover:bg-slate-700"
                          >
                            <Archive className="w-3.5 h-3.5" /> Archive
                          </button>
                        )}
                      </div>
                    )}
                  </div>

                  {editingId === conv.id ? (
                    <div className="mt-3 p-3.5 rounded-lg bg-[#090d16] border border-slate-700 space-y-2.5">
                      <input
                        type="text"
                        value={editTitle}
                        onChange={(e) => setEditTitle(e.target.value)}
                        className="w-full bg-[#0f1623] border border-slate-700 rounded px-3 py-1.5 text-xs text-slate-100"
                      />
                      <textarea
                        rows={2}
                        value={editDescription}
                        onChange={(e) => setEditDescription(e.target.value)}
                        className="w-full bg-[#0f1623] border border-slate-700 rounded px-3 py-1.5 text-xs text-slate-100"
                      />
                      <input
                        type="text"
                        value={editReason}
                        onChange={(e) => setEditReason(e.target.value)}
                        placeholder="Change reason for version history..."
                        className="w-full bg-[#0f1623] border border-slate-700 rounded px-3 py-1.5 text-xs text-slate-100"
                      />
                      <div className="flex justify-end gap-2">
                        <button
                          onClick={() => setEditingId(null)}
                          className="px-3 py-1 rounded text-xs text-slate-400 hover:bg-slate-800"
                        >
                          Cancel
                        </button>
                        <button
                          onClick={() => handleSaveEdit(conv.id)}
                          className="px-3 py-1 rounded bg-indigo-600 text-white text-xs font-medium"
                        >
                          Save New Version
                        </button>
                      </div>
                    </div>
                  ) : (
                    <p className="text-sm text-slate-300 mt-2">{conv.description}</p>
                  )}

                  {conv.versions.length > 0 && (
                    <div className="mt-3 pt-3 border-t border-slate-800/80 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
                      <span className="inline-flex items-center gap-1.5">
                        <History className="w-3.5 h-3.5" />
                        {conv.versions.length} version(s) · Latest v
                        {conv.versions[conv.versions.length - 1]?.version}:{' '}
                        {conv.versions[conv.versions.length - 1]?.change_reason}
                      </span>
                      <span>Updated {new Date(conv.updated_at).toLocaleString()}</span>
                    </div>
                  )}
                </Card>
              ))}
            </div>
          )}

          {/* Accepted Review Lessons & Rejected Recommendations (from Real PostgreSQL Feedback) */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <Card className="p-5">
              <div className="flex items-center gap-2 mb-3">
                <ThumbsUp className="w-4 h-4 text-emerald-400" />
                <h2 className="text-sm font-semibold text-slate-200">
                  Accepted & Corrected Review Lessons ({acceptedLessons.length})
                </h2>
              </div>
              {acceptedLessons.length === 0 ? (
                <p className="text-xs text-slate-500">
                  No accepted or corrected review lessons recorded yet.
                </p>
              ) : (
                <div className="space-y-2.5 max-h-80 overflow-y-auto">
                  {acceptedLessons.map((l) => (
                    <div
                      key={l.feedback_id}
                      className="p-3 rounded-lg bg-[#090d16] border border-slate-800 text-xs"
                    >
                      <div className="flex items-center justify-between gap-2 mb-1">
                        <span className="font-semibold text-emerald-300">{l.title}</span>
                        <span className="font-mono text-[10px] text-slate-500">
                          {l.repository_name}/{l.file_name}
                        </span>
                      </div>
                      {l.corrected_content && (
                        <div className="text-indigo-300 font-mono text-[11px] mb-1">
                          Corrected: {l.corrected_content}
                        </div>
                      )}
                      {l.reason && <p className="text-slate-400">{l.reason}</p>}
                    </div>
                  ))}
                </div>
              )}
            </Card>

            <Card className="p-5">
              <div className="flex items-center gap-2 mb-3">
                <ThumbsDown className="w-4 h-4 text-rose-400" />
                <h2 className="text-sm font-semibold text-slate-200">
                  Rejected Recommendations ({rejectedLessons.length})
                </h2>
              </div>
              {rejectedLessons.length === 0 ? (
                <p className="text-xs text-slate-500">
                  No rejected recommendations recorded yet.
                </p>
              ) : (
                <div className="space-y-2.5 max-h-80 overflow-y-auto">
                  {rejectedLessons.map((l) => (
                    <div
                      key={l.feedback_id}
                      className="p-3 rounded-lg bg-[#090d16] border border-slate-800 text-xs"
                    >
                      <div className="flex items-center justify-between gap-2 mb-1">
                        <span className="font-semibold text-rose-300">{l.title}</span>
                        <span className="font-mono text-[10px] text-slate-500">
                          {l.repository_name}/{l.file_name}
                        </span>
                      </div>
                      <p className="text-slate-400">
                        Reason: {l.reason || 'No rejection reason supplied'}
                      </p>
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
