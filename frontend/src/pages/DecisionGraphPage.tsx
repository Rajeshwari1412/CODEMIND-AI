import { useEffect, useMemo, useState } from 'react';
import { Network } from 'lucide-react';
import { Card, EmptyState, LoadingState, PageHeader, StatusBanner } from '../components/ui';
import { useAuth } from '../hooks/useAuth';
import { apiRequest } from '../services/api';

interface GraphNode {
  id: string;
  type: string;
  label: string;
  metadata: Record<string, unknown>;
}

interface GraphEdge {
  source: string;
  target: string;
  label: string;
}

const TYPE_COLORS: Record<string, string> = {
  workspace: '#6366f1',
  repository: '#0ea5e9',
  convention: '#8b5cf6',
  review: '#f59e0b',
  finding: '#f43f5e',
  feedback: '#10b981',
  memory_event: '#a855f7',
};

const TYPE_COLUMNS: Record<string, number> = {
  workspace: 0,
  repository: 1,
  convention: 1,
  review: 2,
  finding: 3,
  feedback: 4,
  memory_event: 4,
};

export function DecisionGraphPage() {
  const { activeWorkspace } = useAuth();
  const [nodes, setNodes] = useState<GraphNode[]>([]);
  const [edges, setEdges] = useState<GraphEdge[]>([]);
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [typeFilter, setTypeFilter] = useState<string>('all');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!activeWorkspace) return;
    setLoading(true);
    apiRequest<{ nodes: GraphNode[]; edges: GraphEdge[] }>(
      `/analytics/decision-graph?workspace_id=${activeWorkspace.id}`
    )
      .then((data) => {
        setNodes(data.nodes || []);
        setEdges(data.edges || []);
        setSelectedNode(data.nodes?.[0] || null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load graph'))
      .finally(() => setLoading(false));
  }, [activeWorkspace]);

  const visibleNodes = useMemo(
    () => (typeFilter === 'all' ? nodes : nodes.filter((n) => n.type === typeFilter)),
    [nodes, typeFilter]
  );

  const visibleNodeIds = useMemo(() => new Set(visibleNodes.map((n) => n.id)), [visibleNodes]);

  const visibleEdges = useMemo(
    () => edges.filter((e) => visibleNodeIds.has(e.source) && visibleNodeIds.has(e.target)),
    [edges, visibleNodeIds]
  );

  const positionedNodes = useMemo(() => {
    const colBuckets: Record<number, GraphNode[]> = { 0: [], 1: [], 2: [], 3: [], 4: [] };
    visibleNodes.forEach((n) => {
      const col = TYPE_COLUMNS[n.type] ?? 2;
      colBuckets[col].push(n);
    });

    const coords: Record<string, { x: number; y: number }> = {};
    Object.entries(colBuckets).forEach(([colStr, list]) => {
      const col = Number(colStr);
      const x = 95 + col * 185;
      list.forEach((node, idx) => {
        const y = 60 + idx * 66;
        coords[node.id] = { x, y };
      });
    });
    return coords;
  }, [visibleNodes]);

  const svgHeight = useMemo(() => {
    const counts = [0, 1, 2, 3, 4].map(
      (col) => visibleNodes.filter((n) => (TYPE_COLUMNS[n.type] ?? 2) === col).length
    );
    return Math.max(380, Math.max(...counts, 1) * 68 + 80);
  }, [visibleNodes]);

  if (!activeWorkspace) {
    return (
      <EmptyState
        icon={Network}
        title="No workspace selected"
        description="Select a workspace to inspect the Decision Memory Graph."
      />
    );
  }

  return (
    <div>
      <PageHeader
        title="Decision Memory Graph"
        subtitle="Interactive relationship explorer backed strictly by real PostgreSQL & Hindsight records — click any node to inspect evidence"
      />

      {error && <StatusBanner tone="error" title="Graph Error" message={error} />}
      {loading && <LoadingState />}

      {!loading && nodes.length === 0 && (
        <EmptyState
          icon={Network}
          title="No graph nodes recorded"
          description="Register a repository or run a review to populate the decision graph."
        />
      )}

      {!loading && nodes.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <Card className="lg:col-span-2 p-4 overflow-x-auto">
            <div className="flex flex-wrap items-center gap-2 mb-3 text-[11px]">
              <button
                onClick={() => setTypeFilter('all')}
                className={`px-2.5 py-1 rounded border ${
                  typeFilter === 'all'
                    ? 'bg-indigo-600/20 border-indigo-500/40 text-indigo-300'
                    : 'bg-slate-900 border-slate-800 text-slate-400'
                }`}
              >
                All ({nodes.length})
              </button>
              {Object.entries(TYPE_COLORS).map(([type, color]) => {
                const count = nodes.filter((n) => n.type === type).length;
                return (
                  <button
                    key={type}
                    onClick={() => setTypeFilter(type)}
                    className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded border capitalize ${
                      typeFilter === type
                        ? 'bg-slate-800 border-slate-600 text-white'
                        : 'bg-slate-900 border-slate-800 text-slate-300'
                    }`}
                  >
                    <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: color }} />
                    {type.replace('_', ' ')} ({count})
                  </button>
                );
              })}
            </div>
            <svg width={940} height={svgHeight} className="bg-[#090d16] rounded-lg border border-slate-800">
              {visibleEdges.map((e, idx) => {
                const from = positionedNodes[e.source];
                const to = positionedNodes[e.target];
                if (!from || !to) return null;
                const isConnected =
                  selectedNode && (e.source === selectedNode.id || e.target === selectedNode.id);
                return (
                  <g key={idx}>
                    <line
                      x1={from.x}
                      y1={from.y}
                      x2={to.x}
                      y2={to.y}
                      stroke={isConnected ? '#818cf8' : '#334155'}
                      strokeWidth={isConnected ? 2 : 1.2}
                    />
                    {isConnected && (
                      <text
                        x={(from.x + to.x) / 2}
                        y={(from.y + to.y) / 2 - 4}
                        textAnchor="middle"
                        fill="#a5b4fc"
                        fontSize={9}
                        fontFamily="monospace"
                      >
                        {e.label}
                      </text>
                    )}
                  </g>
                );
              })}

              {visibleNodes.map((n) => {
                const pos = positionedNodes[n.id];
                if (!pos) return null;
                const isSelected = selectedNode?.id === n.id;
                const color = TYPE_COLORS[n.type] || '#64748b';
                return (
                  <g
                    key={n.id}
                    transform={`translate(${pos.x}, ${pos.y})`}
                    onClick={() => setSelectedNode(n)}
                    className="cursor-pointer"
                  >
                    <rect
                      x={-78}
                      y={-20}
                      width={156}
                      height={40}
                      rx={8}
                      fill={isSelected ? '#1e293b' : '#0f1623'}
                      stroke={isSelected ? '#ffffff' : color}
                      strokeWidth={isSelected ? 2 : 1.3}
                    />
                    <text textAnchor="middle" y={-3} fill={color} fontSize={9} fontFamily="monospace">
                      {n.type.toUpperCase()}
                    </text>
                    <text textAnchor="middle" y={11} fill="#e2e8f0" fontSize={10}>
                      {n.label.length > 21 ? `${n.label.slice(0, 20)}…` : n.label}
                    </text>
                  </g>
                );
              })}
            </svg>
          </Card>

          <Card className="p-5">
            <h2 className="text-sm font-semibold text-slate-200 mb-3">Node Evidence Inspector</h2>
            {selectedNode ? (
              <div className="space-y-3 text-xs">
                <div>
                  <span className="text-slate-400">Type:</span>{' '}
                  <span className="font-mono text-indigo-300 uppercase">{selectedNode.type}</span>
                </div>
                <div>
                  <span className="text-slate-400">Label:</span>
                  <div className="text-sm font-medium text-white mt-0.5">{selectedNode.label}</div>
                </div>
                <div>
                  <span className="text-slate-400 block mb-1">Recorded Metadata & Evidence:</span>
                  <pre className="p-3 rounded-lg bg-[#090d16] border border-slate-800 text-[11px] font-mono text-slate-300 whitespace-pre-wrap overflow-x-auto">
                    {JSON.stringify(selectedNode.metadata, null, 2)}
                  </pre>
                </div>
                <div>
                  <span className="text-slate-400 block mb-1">Connected Relationships:</span>
                  <ul className="space-y-1 text-slate-300">
                    {edges
                      .filter((e) => e.source === selectedNode.id || e.target === selectedNode.id)
                      .map((e, i) => (
                        <li key={i} className="font-mono text-[11px]">
                          {e.source === selectedNode.id
                            ? `→ [${e.label}] → ${e.target}`
                            : `← [${e.label}] ← ${e.source}`}
                        </li>
                      ))}
                  </ul>
                </div>
              </div>
            ) : (
              <p className="text-xs text-slate-500">Click any node in the graph to inspect its evidence.</p>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
