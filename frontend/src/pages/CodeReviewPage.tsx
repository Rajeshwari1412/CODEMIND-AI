import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import Editor from '@monaco-editor/react';
import { Brain, Code2, FileCode2, GitBranch, Play, Upload } from 'lucide-react';
import { Card, EmptyState, PageHeader, StatusBanner } from '../components/ui';
import { useAuth } from '../hooks/useAuth';
import { apiRequest } from '../services/api';
import { Repository, Review } from '../types';

const SAMPLE_SNIPPET = `import sqlite3
from fastapi import APIRouter

router = APIRouter()

@router.get("/invoices")
def get_invoice(customer_id: str):
    conn = sqlite3.connect("payments.db")
    cursor = conn.cursor()
    query = "SELECT * FROM invoices WHERE customer_id = '" + customer_id + "'"
    cursor.execute(query)
    return {"rows": cursor.fetchall()}
`;

export function CodeReviewPage() {
  const { activeWorkspace, hasPermission } = useAuth();
  const canSubmitReview = hasPermission('reviews:submit');
  const canManageProjects = hasPermission('projects:manage');
  const navigate = useNavigate();
  const [repos, setRepos] = useState<Repository[]>([]);
  const [repoId, setRepoId] = useState('');
  const [mode, setMode] = useState<'snippet' | 'upload' | 'diff'>('snippet');
  const [fileName, setFileName] = useState('invoice_routes.py');
  const [code, setCode] = useState(SAMPLE_SNIPPET);
  const [commitHash, setCommitHash] = useState('');
  const [useMemory, setUseMemory] = useState(true);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!activeWorkspace) return;
    apiRequest<Repository[]>(`/repositories?workspace_id=${activeWorkspace.id}`)
      .then((list) => {
        setRepos(list);
        if (list.length > 0) setRepoId(list[0].id);
      })
      .catch(() => {});
  }, [activeWorkspace]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!repoId) {
      setError('Please select or register a repository first.');
      return;
    }
    setSubmitting(true);
    setError('');
    try {
      let review: Review;
      if (mode === 'upload') {
        if (!selectedFile) {
          setError('Choose a .py, .diff, or .patch file to upload.');
          setSubmitting(false);
          return;
        }
        const form = new FormData();
        form.append('repository_id', repoId);
        form.append('use_memory', String(useMemory));
        if (commitHash.trim()) form.append('commit_hash', commitHash.trim());
        form.append('file', selectedFile);
        review = await apiRequest<Review>('/reviews/upload', {
          method: 'POST',
          body: form,
        });
      } else {
        review = await apiRequest<Review>('/reviews', {
          method: 'POST',
          body: JSON.stringify({
            repository_id: repoId,
            code,
            file_name: fileName.trim() || 'submission.py',
            submission_type: mode,
            commit_hash: commitHash.trim() || null,
            use_memory: useMemory,
          }),
        });
      }
      navigate(`/reviews/${review.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Review failed');
    } finally {
      setSubmitting(false);
    }
  };

  if (!canSubmitReview) {
    return (
      <div className="space-y-4">
        <PageHeader
          title="Intelligent Code Review"
          subtitle="Runs Ruff + Bandit static analysis, recalls Hindsight team memories, and generates structured recommendations"
        />
        <StatusBanner
          tone="warning"
          title="Read-Only Access"
          message="Your current role does not include permission to submit new code reviews. You can inspect past reviews in Review History."
        />
        <button
          type="button"
          onClick={() => navigate('/reviews')}
          className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium"
        >
          View Review History
        </button>
      </div>
    );
  }

  if (!activeWorkspace) {
    return (
      <EmptyState
        icon={Code2}
        title="No workspace selected"
        description="Select or create a workspace first."
      />
    );
  }

  return (
    <div>
      <PageHeader
        title="Intelligent Code Review"
        subtitle="Runs Ruff + Bandit static analysis, recalls Hindsight team memories, and generates structured recommendations"
      />

      {error && (
        <div className="mb-5">
          <StatusBanner tone="error" title="Submission Error" message={error} />
        </div>
      )}

      {repos.length === 0 ? (
        <EmptyState
          icon={FileCode2}
          title="Register a repository first"
          description="Code reviews belong to a repository inside your workspace so Hindsight memories stay scoped accurately."
          action={
            canManageProjects ? (
              <button
                onClick={() => navigate('/repositories')}
                className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-xs font-medium"
              >
                Go to Repositories
              </button>
            ) : undefined
          }
        />
      ) : (
        <form onSubmit={handleSubmit} className="space-y-5">
          <Card className="p-5">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">Repository</label>
                <select
                  value={repoId}
                  onChange={(e) => setRepoId(e.target.value)}
                  className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100"
                >
                  {repos.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.name} ({r.language})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">File Name</label>
                <input
                  type="text"
                  value={fileName}
                  onChange={(e) => setFileName(e.target.value)}
                  placeholder="routes/payments.py"
                  className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">
                  Commit Hash (optional)
                </label>
                <input
                  type="text"
                  value={commitHash}
                  onChange={(e) => setCommitHash(e.target.value)}
                  placeholder="e.g. a1b2c3d"
                  className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100 font-mono"
                />
              </div>
            </div>

            {/* Mode Tabs + Hindsight Toggle */}
            <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-800/80">
              <div className="flex items-center gap-2">
                {[
                  { id: 'snippet', label: 'Paste Python Code', icon: Code2 },
                  { id: 'upload', label: 'Upload .py File', icon: Upload },
                  { id: 'diff', label: 'Submit Git Diff', icon: GitBranch },
                ].map((tab) => {
                  const Icon = tab.icon;
                  return (
                    <button
                      key={tab.id}
                      type="button"
                      onClick={() => setMode(tab.id as 'snippet' | 'upload' | 'diff')}
                      className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border ${
                        mode === tab.id
                          ? 'bg-indigo-600/20 border-indigo-500/50 text-indigo-300'
                          : 'bg-slate-900 border-slate-800 text-slate-400 hover:text-slate-200'
                      }`}
                    >
                      <Icon className="w-3.5 h-3.5" />
                      {tab.label}
                    </button>
                  );
                })}
              </div>

              <label className="inline-flex items-center gap-2 text-xs text-slate-300 cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={useMemory}
                  onChange={(e) => setUseMemory(e.target.checked)}
                  className="rounded border-slate-600 bg-slate-900 text-indigo-500"
                />
                <Brain className="w-4 h-4 text-violet-400" />
                <span>Recall Hindsight Team Memory</span>
              </label>
            </div>
          </Card>

          {/* Code Input Area */}
          {mode === 'upload' ? (
            <Card className="p-8 text-center">
              <Upload className="w-8 h-8 text-indigo-400 mx-auto mb-3" />
              <div className="text-sm font-medium text-slate-200 mb-1">
                Upload Python (.py) or Diff (.diff / .patch) File
              </div>
              <p className="text-xs text-slate-400 mb-4">
                Max 512 KB. Uploaded code is never executed; analyzed statically with Ruff and Bandit.
              </p>
              <input
                type="file"
                accept=".py,.diff,.patch"
                onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
                className="text-xs text-slate-300 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:bg-indigo-600 file:text-white file:text-xs file:font-medium hover:file:bg-indigo-500"
              />
              {selectedFile && (
                <div className="mt-3 text-xs text-emerald-300 font-mono">
                  Selected: {selectedFile.name} ({selectedFile.size} bytes)
                </div>
              )}
            </Card>
          ) : (
            <Card className="overflow-hidden">
              <div className="px-4 py-2.5 bg-[#0b101b] border-b border-slate-800 flex items-center justify-between text-xs text-slate-400">
                <span className="font-mono">
                  {mode === 'diff' ? 'Unified Git Diff Input' : fileName}
                </span>
                <span>{code.split('\n').length} lines</span>
              </div>
              <div className="h-[380px]">
                <Editor
                  height="100%"
                  language={mode === 'diff' ? 'diff' : 'python'}
                  theme="vs-dark"
                  value={code}
                  onChange={(val) => setCode(val || '')}
                  options={{
                    minimap: { enabled: false },
                    fontSize: 13,
                    scrollBeyondLastLine: false,
                    automaticLayout: true,
                  }}
                />
              </div>
            </Card>
          )}

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium disabled:opacity-50"
            >
              <Play className="w-4 h-4" />
              {submitting ? 'Analyzing & Recalling Memory...' : 'Start Intelligent Review'}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
