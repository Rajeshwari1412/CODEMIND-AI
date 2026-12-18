import { useEffect, useState } from 'react';
import { BarChart3 } from 'lucide-react';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Card, EmptyState, LoadingState, PageHeader, StatusBanner } from '../components/ui';
import { useAuth } from '../hooks/useAuth';
import { apiRequest } from '../services/api';

interface TrendPoint {
  date: string;
  reviews: number;
  memory_active: number;
  avg_latency_ms: number;
}

interface AuditEntry {
  id: string;
  action: string;
  resource_type: string;
  resource_id?: string | null;
  details?: Record<string, unknown> | null;
  created_at: string;
}

export function AnalyticsPage() {
  const { activeWorkspace, hasPermission } = useAuth();
  const canViewAuditLogs = hasPermission('team_activity:read');
  const [trends, setTrends] = useState<TrendPoint[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditEntry[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError('');
    const trendsReq = apiRequest<{ trends: TrendPoint[] }>(
      `/analytics/review-trends?workspace_id=${activeWorkspace.id}`
    );
    const auditReq = canViewAuditLogs
      ? apiRequest<AuditEntry[]>(`/analytics/audit-logs?workspace_id=${activeWorkspace.id}`)
      : Promise.resolve<AuditEntry[]>([]);

    Promise.all([trendsReq, auditReq])
      .then(([tRes, aRes]) => {
        setTrends(tRes.trends || []);
        setAuditLogs(aRes || []);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load analytics'))
      .finally(() => setLoading(false));
  }, [activeWorkspace, canViewAuditLogs]);

  if (!activeWorkspace) {
    return (
      <EmptyState
        icon={BarChart3}
        title="No workspace selected"
        description="Select a workspace to inspect review trends and audit logs."
      />
    );
  }

  return (
    <div>
      <PageHeader
        title="Analytics & Audit Trail"
        subtitle="Measured review volume, memory-enabled review trends, latency, and immutable audit events"
      />

      {error && <StatusBanner tone="error" title="Error" message={error} />}
      {loading && <LoadingState />}

      {!loading && (
        <div className="space-y-6">
          <Card className="p-5">
            <h2 className="text-sm font-semibold text-slate-200 mb-4">
              Review Volume & Hindsight Memory Adoption Over Time
            </h2>
            {trends.length === 0 ? (
              <p className="text-xs text-slate-500 py-8 text-center">
                No review trends available yet.
              </p>
            ) : (
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={trends}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="date" stroke="#94a3b8" fontSize={12} />
                    <YAxis stroke="#94a3b8" fontSize={12} allowDecimals={false} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#0f1623',
                        borderColor: '#334155',
                        fontSize: '12px',
                      }}
                    />
                    <Legend />
                    <Line type="monotone" dataKey="reviews" name="Total Reviews" stroke="#6366f1" strokeWidth={2} />
                    <Line type="monotone" dataKey="memory_active" name="Memory-Active Reviews" stroke="#10b981" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </Card>

          <Card className="p-5">
            <h2 className="text-sm font-semibold text-slate-200 mb-4">
              Audit Log Trail ({canViewAuditLogs ? auditLogs.length : 'Restricted'})
            </h2>
            {!canViewAuditLogs ? (
              <p className="text-xs text-slate-400">
                Detailed workspace audit events are restricted to Team Leads and Admins.
              </p>
            ) : auditLogs.length === 0 ? (
              <p className="text-xs text-slate-500">No audit entries recorded yet.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-800 text-slate-400">
                      <th className="py-2 pr-4">Action</th>
                      <th className="py-2 pr-4">Resource</th>
                      <th className="py-2 pr-4">Details</th>
                      <th className="py-2">Timestamp</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {auditLogs.map((log) => (
                      <tr key={log.id}>
                        <td className="py-2.5 pr-4 font-mono text-indigo-300">{log.action}</td>
                        <td className="py-2.5 pr-4 text-slate-300">
                          {log.resource_type}
                        </td>
                        <td className="py-2.5 pr-4 font-mono text-[11px] text-slate-400 max-w-md truncate">
                          {log.details ? JSON.stringify(log.details) : '—'}
                        </td>
                        <td className="py-2.5 text-slate-500 whitespace-nowrap">
                          {new Date(log.created_at).toLocaleString()}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
