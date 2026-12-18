import React, { useCallback, useEffect, useState } from 'react';
import { Brain, Plus, Search, Sparkles } from 'lucide-react';
import { Card, EmptyState, LoadingState, PageHeader, StatusBanner } from '../components/ui';
import { useAuth } from '../hooks/useAuth';
import { apiRequest } from '../services/api';
import { MemoryEvent, RecalledMemory } from '../types';

export function MemoryExplorerPage() {
  const { activeWorkspace, hasPermission } = useAuth();
  const canManageMemory = hasPermission('memory:manage');
  const canReadMemory = hasPermission('memory:read');
  const [events, setEvents] = useState<MemoryEvent[]>([]);
  const [memories, setMemories] = useState<Array<{ id: string; text: string; type: string; tags?: string[] }>>([]);
  const [memoryWarning, setMemoryWarning] = useState('');
  const [loading, setLoading] = useState(false);

  const [retainText, setRetainText] = useState('');
  const [retainTopic, setRetainTopic] = useState('team_convention');
  const [retaining, setRetaining] = useState(false);

  const [recallQuery, setRecallQuery] = useState('');
  const [recallResults, setRecallResults] = useState<RecalledMemory[]>([]);
  const [recalling, setRecalling] = useState(false);

  const [reflectQuery, setReflectQuery] = useState(
    'What recurring coding mistakes, accepted conventions, and rejected suggestions exist in this team?'
  );
  const [reflectionText, setReflectionText] = useState('');
  const [reflecting, setReflecting] = useState(false);
  const [statusMsg, setStatusMsg] = useState('');

  const loadAll = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    try {
      const [evList, memRes] = await Promise.all([
        apiRequest<MemoryEvent[]>(`/memory/events?workspace_id=${activeWorkspace.id}`),
        apiRequest<{ memories: Array<{ id: string; text: string; type: string; tags?: string[] }>; warning?: string }>(
          `/memory/list?workspace_id=${activeWorkspace.id}`
        ),
      ]);
      setEvents(evList);
      setMemories(memRes.memories || []);
      setMemoryWarning(memRes.warning || '');
    } catch {
      // handled gracefully
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleRetain = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace || !retainText.trim()) return;
    setRetaining(true);
    setStatusMsg('');
    try {
      const res = await apiRequest<{ success: boolean; reference?: string; warning?: string }>('/memory/retain', {
        method: 'POST',
        body: JSON.stringify({
          workspace_id: activeWorkspace.id,
          content: retainText.trim(),
          topic: retainTopic,
          verification_status: 'verified',
        }),
      });
      setStatusMsg(
        res.success
          ? `Retained to Hindsight bank (${res.reference || 'ok'}).`
          : res.warning || 'Retain did not complete.'
      );
      setRetainText('');
      await loadAll();
    } finally {
      setRetaining(false);
    }
  };

  const handleRecall = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace || !recallQuery.trim()) return;
    setRecalling(true);
    try {
      const res = await apiRequest<{ results: RecalledMemory[]; warning?: string }>('/memory/recall', {
        method: 'POST',
        body: JSON.stringify({
          workspace_id: activeWorkspace.id,
          query: recallQuery.trim(),
        }),
      });
      setRecallResults(res.results || []);
      if (res.warning) setMemoryWarning(res.warning);
    } finally {
      setRecalling(false);
    }
  };

  const handleReflect = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace || !reflectQuery.trim()) return;
    setReflecting(true);
    try {
      const res = await apiRequest<{ reflection?: string; warning?: string }>('/memory/reflect', {
        method: 'POST',
        body: JSON.stringify({
          workspace_id: activeWorkspace.id,
          query: reflectQuery.trim(),
        }),
      });
      setReflectionText(res.reflection || res.warning || 'No reflection output returned.');
      await loadAll();
    } finally {
      setReflecting(false);
    }
  };

  if (!activeWorkspace) {
    return (
      <EmptyState
        icon={Brain}
        title="No workspace selected"
        description="Select a workspace to inspect its isolated Hindsight memory bank."
      />
    );
  }

  return (
    <div>
      <PageHeader
        title="Hindsight Memory Explorer"
        subtitle={`Workspace Bank: ${activeWorkspace.hindsight_bank_id} — Retain, Recall, Reflect, and Event Audit`}
      />

      {memoryWarning && (
        <div className="mb-5">
          <StatusBanner tone="warning" title="Hindsight Connection Status" message={memoryWarning} />
        </div>
      )}
      {statusMsg && (
        <div className="mb-5">
          <StatusBanner tone="info" title="Memory Operation" message={statusMsg} />
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 mb-6">
        {/* Retain */}
        <Card className="p-5">
          <div className="flex items-center gap-2 mb-3">
            <Plus className="w-4 h-4 text-emerald-400" />
            <h2 className="text-sm font-semibold text-slate-200">Retain Engineering Memory</h2>
          </div>
          {canManageMemory ? (
            <form onSubmit={handleRetain} className="space-y-3">
              <select
                value={retainTopic}
                onChange={(e) => setRetainTopic(e.target.value)}
                className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-100"
              >
                <option value="team_convention">Team Convention</option>
                <option value="security">Security Lesson</option>
                <option value="architecture">Architecture Decision</option>
                <option value="verified_fix">Verified Fix</option>
              </select>
              <textarea
                rows={3}
                required
                value={retainText}
                onChange={(e) => setRetainText(e.target.value)}
                placeholder="e.g. Payments API requires parameterized SQLAlchemy queries and Pydantic v2 validation for all endpoints."
                className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-100"
              />
              <button
                type="submit"
                disabled={retaining}
                className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-medium disabled:opacity-50"
              >
                {retaining ? 'Retaining...' : 'Retain to Hindsight'}
              </button>
            </form>
          ) : (
            <p className="text-xs text-slate-400">
              Retaining manual workspace memories is restricted to Team Leads and Admins.
            </p>
          )}
        </Card>

        {/* Recall */}
        {canReadMemory && (
          <Card className="p-5">
          <div className="flex items-center gap-2 mb-3">
            <Search className="w-4 h-4 text-indigo-400" />
            <h2 className="text-sm font-semibold text-slate-200">Recall Relevant Memories</h2>
          </div>
          <form onSubmit={handleRecall} className="flex gap-2 mb-3">
            <input
              type="text"
              required
              value={recallQuery}
              onChange={(e) => setRecallQuery(e.target.value)}
              placeholder="Query team conventions, SQL rules, error handling..."
              className="flex-1 bg-[#090d16] border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-100"
            />
            <button
              type="submit"
              disabled={recalling}
              className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium disabled:opacity-50"
            >
              {recalling ? 'Searching...' : 'Recall'}
            </button>
          </form>
          <div className="space-y-2 max-h-44 overflow-y-auto">
            {recallResults.length === 0 ? (
              <p className="text-xs text-slate-500">Run a recall query to inspect retrieved Hindsight facts.</p>
            ) : (
              recallResults.map((r, i) => (
                <div key={r.id || i} className="p-2.5 rounded-lg bg-[#090d16] border border-slate-800 text-xs">
                  <span className="font-mono text-[10px] text-violet-300 uppercase mr-2">{r.type}</span>
                  <span className="text-slate-300">{r.text}</span>
                </div>
              ))
            )}
          </div>
        </Card>
        )}
      </div>

      {/* Reflect */}
      <Card className="p-5 mb-6">
        <div className="flex items-center gap-2 mb-3">
          <Sparkles className="w-4 h-4 text-violet-400" />
          <h2 className="text-sm font-semibold text-slate-200">Hindsight Reflect (Synthesized Insights)</h2>
        </div>
        {canManageMemory ? (
          <form onSubmit={handleReflect} className="flex flex-col sm:flex-row gap-2 mb-3">
            <input
              type="text"
              required
              value={reflectQuery}
              onChange={(e) => setReflectQuery(e.target.value)}
              className="flex-1 bg-[#090d16] border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-100"
            />
            <button
              type="submit"
              disabled={reflecting}
              className="px-4 py-2 rounded-lg bg-violet-600 hover:bg-violet-500 text-white text-xs font-medium disabled:opacity-50"
            >
              {reflecting ? 'Synthesizing...' : 'Run Reflect'}
            </button>
          </form>
        ) : (
          <p className="text-xs text-slate-400 mb-2">
            Triggering new Hindsight synthesis runs requires Team Lead or Admin access.
          </p>
        )}
        {reflectionText && (
          <div className="p-4 rounded-lg bg-[#090d16] border border-slate-800 text-xs text-slate-200 whitespace-pre-wrap leading-relaxed">
            {reflectionText}
          </div>
        )}
      </Card>

      {/* Live Memories + Events */}
      {loading ? (
        <LoadingState />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <Card className="p-5">
            <h2 className="text-sm font-semibold text-slate-200 mb-3">
              Stored Hindsight Memory Units ({memories.length})
            </h2>
            {memories.length === 0 ? (
              <p className="text-xs text-slate-500">No live Hindsight memory units listed.</p>
            ) : (
              <div className="space-y-2 max-h-80 overflow-y-auto">
                {memories.map((m, idx) => (
                  <div key={m.id || idx} className="p-3 rounded-lg bg-[#090d16] border border-slate-800 text-xs">
                    <div className="font-mono text-[10px] text-indigo-300 uppercase mb-1">{m.type}</div>
                    <p className="text-slate-300">{m.text}</p>
                  </div>
                ))}
              </div>
            )}
          </Card>

          <Card className="p-5">
            <h2 className="text-sm font-semibold text-slate-200 mb-3">
              PostgreSQL Memory Operation Log ({events.length})
            </h2>
            {events.length === 0 ? (
              <p className="text-xs text-slate-500">No memory events logged yet.</p>
            ) : (
              <div className="divide-y divide-slate-800/80 max-h-80 overflow-y-auto">
                {events.map((ev) => (
                  <div key={ev.id} className="py-2.5 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-indigo-300 uppercase">{ev.event_type}</span>
                      <span className="text-[11px] text-slate-400">{ev.status}</span>
                    </div>
                    <div className="text-slate-400 mt-0.5 truncate">
                      {ev.error_message || ev.hindsight_reference || 'Recorded'}
                    </div>
                    <div className="text-[10px] text-slate-500 mt-0.5">
                      {new Date(ev.created_at).toLocaleString()}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
