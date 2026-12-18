import React, { useCallback, useEffect, useState } from 'react';
import { FolderGit2, Plus, Trash2 } from 'lucide-react';
import { Card, EmptyState, LoadingState, PageHeader, StatusBanner } from '../components/ui';
import { useAuth } from '../hooks/useAuth';
import { apiRequest } from '../services/api';
import { Repository } from '../types';

export function RepositoriesPage() {
  const { activeWorkspace, hasPermission } = useAuth();
  const canManageProjects = hasPermission('projects:manage');
  const [repos, setRepos] = useState<Repository[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [name, setName] = useState('');
  const [language, setLanguage] = useState('python');
  const [url, setUrl] = useState('');
  const [saving, setSaving] = useState(false);

  const loadRepos = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError('');
    try {
      const list = await apiRequest<Repository[]>(
        `/repositories?workspace_id=${activeWorkspace.id}`
      );
      setRepos(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load repositories');
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace]);

  useEffect(() => {
    loadRepos();
  }, [loadRepos]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace || !name.trim()) return;
    setSaving(true);
    setError('');
    try {
      await apiRequest('/repositories', {
        method: 'POST',
        body: JSON.stringify({
          workspace_id: activeWorkspace.id,
          name: name.trim(),
          language,
          repository_url: url.trim() || null,
        }),
      });
      setName('');
      setUrl('');
      await loadRepos();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create repository');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: string) => {
    setError('');
    try {
      await apiRequest(`/repositories/${id}`, { method: 'DELETE' });
      await loadRepos();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete repository');
    }
  };

  if (!activeWorkspace) {
    return (
      <EmptyState
        icon={FolderGit2}
        title="No workspace selected"
        description="Select or create a workspace before registering repositories."
      />
    );
  }

  return (
    <div>
      <PageHeader
        title="Repository Management"
        subtitle={`Register and manage repositories inside ${activeWorkspace.name}`}
      />

      {error && (
        <div className="mb-5">
          <StatusBanner tone="error" title="Repository Error" message={error} />
        </div>
      )}

      {canManageProjects ? (
        <Card className="p-5 mb-6">
          <h2 className="text-sm font-semibold text-slate-200 mb-3">Register Repository</h2>
          <form onSubmit={handleCreate} className="grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
            <div>
              <label className="block text-xs text-slate-400 mb-1">Repository Name</label>
              <input
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="payments-api"
                className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-indigo-500"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Language</label>
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-indigo-500"
              >
                <option value="python">Python</option>
                <option value="typescript">TypeScript</option>
              </select>
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Repository URL (optional)</label>
              <input
                type="url"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder="https://github.com/org/repo"
                className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-indigo-500"
              />
            </div>
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium disabled:opacity-50"
            >
              <Plus className="w-4 h-4" />
              {saving ? 'Adding...' : 'Add Repository'}
            </button>
          </form>
        </Card>
      ) : (
        <div className="mb-6">
          <StatusBanner
            tone="info"
            title="Read-Only Repository Directory"
            message="Team Leads and Admins can register or remove repositories in this workspace."
          />
        </div>
      )}

      {loading ? (
        <LoadingState />
      ) : repos.length === 0 ? (
        <EmptyState
          icon={FolderGit2}
          title="No repositories registered"
          description="Register a repository above to begin submitting Python code, files, or Git diffs."
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {repos.map((repo) => (
            <Card key={repo.id} className="p-5 flex flex-col justify-between">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <FolderGit2 className="w-4 h-4 text-indigo-400 shrink-0" />
                    <h3 className="text-sm font-semibold text-slate-100">{repo.name}</h3>
                  </div>
                  <span className="text-[11px] px-2 py-0.5 rounded bg-slate-800 text-slate-300 uppercase">
                    {repo.language}
                  </span>
                </div>
                {repo.repository_url && (
                  <p className="text-xs text-slate-400 mt-2 truncate">{repo.repository_url}</p>
                )}
                <p className="text-[11px] text-slate-500 mt-2">
                  Added {new Date(repo.created_at).toLocaleDateString()}
                </p>
              </div>
              {canManageProjects && (
                <div className="mt-4 pt-3 border-t border-slate-800/80 flex justify-end">
                  <button
                    onClick={() => handleDelete(repo.id)}
                    className="inline-flex items-center gap-1.5 text-xs text-rose-400 hover:text-rose-300"
                  >
                    <Trash2 className="w-3.5 h-3.5" /> Remove
                  </button>
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
