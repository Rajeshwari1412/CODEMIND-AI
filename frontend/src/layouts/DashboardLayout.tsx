import React, { useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  Activity,
  AlertOctagon,
  BarChart3,
  Brain,
  Code2,
  Dna,
  FolderGit2,
  GitCompareArrows,
  LayoutDashboard,
  LogOut,
  Menu,
  Network,
  Plus,
  Settings,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  UserCircle2,
  Users,
  X,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { apiRequest } from '../services/api';

const NAV_GROUPS: Array<{
  label: string;
  items: Array<{
    to: string;
    label: string;
    icon: React.ComponentType<{ className?: string }>;
    adminOnly?: boolean;
    permission?: string;
  }>;
}> = [
  {
    label: 'Workspace',
    items: [
      { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
      { to: '/repositories', label: 'Repositories', icon: FolderGit2 },
      { to: '/review', label: 'Code Review', icon: Code2, permission: 'reviews:submit' },
      { to: '/reviews', label: 'Review History', icon: Activity },
    ],
  },
  {
    label: 'Hindsight Memory Lab',
    items: [
      { to: '/replay-lab', label: 'Memory Replay Lab', icon: GitCompareArrows },
      { to: '/team-dna', label: 'Team DNA', icon: Dna },
      { to: '/memory-explorer', label: 'Memory Explorer', icon: Brain },
    ],
  },
  {
    label: 'Engineering Intelligence',
    items: [
      { to: '/mistake-dna', label: 'Mistake DNA', icon: AlertOctagon },
      { to: '/decision-graph', label: 'Decision Graph', icon: Network },
      { to: '/conflicts', label: 'Conflict Detector', icon: Sparkles },
      { to: '/risk-radar', label: 'Review Risk Radar', icon: ShieldAlert },
      { to: '/analytics', label: 'Analytics', icon: BarChart3 },
    ],
  },
  {
    label: 'Governance',
    items: [
      { to: '/admin/users', label: 'User Management', icon: ShieldAlert, adminOnly: true },
      { to: '/team', label: 'Team & Invites', icon: Users },
      { to: '/profile', label: 'My Profile', icon: UserCircle2 },
      { to: '/account-settings', label: 'Account Security', icon: ShieldCheck },
      { to: '/settings', label: 'Workspace Settings', icon: Settings },
    ],
  },
];

export function DashboardLayout() {
  const { user, workspaces, activeWorkspace, setActiveWorkspaceId, refreshWorkspaces, logout, hasPermission } = useAuth();
  const canManageProjects = hasPermission('projects:manage');
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [showNewWsModal, setShowNewWsModal] = useState(false);
  const [newWsName, setNewWsName] = useState('');
  const [newWsDesc, setNewWsDesc] = useState('');
  const [creatingWs, setCreatingWs] = useState(false);
  const [wsError, setWsError] = useState('');

  const handleCreateWorkspace = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newWsName.trim()) return;
    setCreatingWs(true);
    setWsError('');
    try {
      const created = await apiRequest<{ id: string }>('/workspaces', {
        method: 'POST',
        body: JSON.stringify({ name: newWsName.trim(), description: newWsDesc.trim() || null }),
      });
      await refreshWorkspaces();
      setActiveWorkspaceId(created.id);
      setNewWsName('');
      setNewWsDesc('');
      setShowNewWsModal(false);
    } catch (err) {
      setWsError(err instanceof Error ? err.message : 'Failed to create workspace');
    } finally {
      setCreatingWs(false);
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const sidebarContent = (
    <div className="flex flex-col h-full bg-[#0b101b] border-r border-slate-800/90 w-64">
      <div className="px-4 py-4 border-b border-slate-800/80 flex items-center justify-between">
        <Link to="/dashboard" className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-indigo-600/20 border border-indigo-500/40 flex items-center justify-center">
            <Brain className="w-4 h-4 text-indigo-400" />
          </div>
          <div>
            <div className="text-sm font-semibold text-slate-100 leading-tight">CodeMind AI</div>
            <div className="text-[11px] text-slate-400">Hindsight Memory Agent</div>
          </div>
        </Link>
        <button
          onClick={() => setSidebarOpen(false)}
          className="lg:hidden text-slate-400 hover:text-slate-200"
          aria-label="Close navigation"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      {/* Workspace Selector */}
      <div className="p-3 border-b border-slate-800/80">
        <div className="flex items-center justify-between mb-1.5">
          <span className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
            Workspace
          </span>
          {canManageProjects && (
            <button
              onClick={() => setShowNewWsModal(true)}
              className="text-xs text-indigo-400 hover:text-indigo-300 inline-flex items-center gap-1"
              title="Create Workspace"
            >
              <Plus className="w-3.5 h-3.5" /> New
            </button>
          )}
        </div>
        {workspaces.length > 0 ? (
          <select
            value={activeWorkspace?.id || ''}
            onChange={(e) => setActiveWorkspaceId(e.target.value)}
            className="w-full bg-[#111827] border border-slate-700/80 rounded-lg px-2.5 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-indigo-500"
          >
            {workspaces.map((w) => (
              <option key={w.id} value={w.id}>
                {w.name} ({w.role || 'member'})
              </option>
            ))}
          </select>
        ) : canManageProjects ? (
          <button
            onClick={() => setShowNewWsModal(true)}
            className="w-full py-1.5 px-2.5 rounded-lg bg-indigo-600/20 border border-indigo-500/40 text-indigo-300 text-xs font-medium hover:bg-indigo-600/30"
          >
            + Create First Workspace
          </button>
        ) : (
          <div className="text-[11px] text-slate-500 py-1">
            No workspace assigned yet.
          </div>
        )}
        {activeWorkspace && (
          <div className="mt-1.5 text-[10px] font-mono text-slate-500 truncate">
            Bank: {activeWorkspace.hindsight_bank_id}
          </div>
        )}
      </div>

      {/* Nav Links */}
      <nav className="flex-1 overflow-y-auto px-3 py-3 space-y-5">
        {NAV_GROUPS.map((group) => (
          <div key={group.label}>
            <div className="px-2 mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
              {group.label}
            </div>
            <div className="space-y-0.5">
              {group.items
                .filter(
                  (item) =>
                    (!item.adminOnly || user?.role === 'admin') &&
                    (!item.permission || hasPermission(item.permission))
                )
                .map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    onClick={() => setSidebarOpen(false)}
                    className={({ isActive }) =>
                      `flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-xs font-medium transition-colors ${
                        isActive
                          ? 'bg-indigo-600/15 text-indigo-300 border border-indigo-500/30'
                          : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/50 border border-transparent'
                      }`
                    }
                  >
                    <Icon className="w-4 h-4 shrink-0" />
                    <span>{item.label}</span>
                  </NavLink>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      {/* User Footer */}
      <div className="p-3 border-t border-slate-800/80 flex items-center justify-between gap-2">
        <div className="min-w-0">
          <div className="flex items-center gap-1.5">
            <span className="text-xs font-medium text-slate-200 truncate">{user?.name}</span>
            {user?.role && (
              <span className="px-1.5 py-0.5 rounded bg-indigo-500/15 border border-indigo-500/30 text-[10px] font-mono uppercase text-indigo-300 shrink-0">
                {user.role.replace('_', ' ')}
              </span>
            )}
          </div>
          <div className="text-[11px] text-slate-500 truncate">{user?.email}</div>
        </div>
        <button
          onClick={handleLogout}
          className="p-1.5 rounded-lg text-slate-400 hover:text-rose-300 hover:bg-slate-800/70"
          title="Sign Out"
          aria-label="Sign Out"
        >
          <LogOut className="w-4 h-4" />
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-[#090d16] text-slate-100">
      {/* Desktop sidebar */}
      <aside className="hidden lg:block shrink-0 sticky top-0 h-screen">{sidebarContent}</aside>

      {/* Mobile drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-black/70" onClick={() => setSidebarOpen(false)} />
          <div className="relative z-10 h-full">{sidebarContent}</div>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="lg:hidden flex items-center justify-between px-4 py-3 border-b border-slate-800 bg-[#0b101b]">
          <button
            onClick={() => setSidebarOpen(true)}
            className="p-1.5 rounded-lg text-slate-300 hover:bg-slate-800"
            aria-label="Open navigation"
          >
            <Menu className="w-5 h-5" />
          </button>
          <span className="text-sm font-semibold">CodeMind AI</span>
          <span className="text-xs text-slate-400 truncate max-w-[120px]">
            {activeWorkspace?.name || 'No Workspace'}
          </span>
        </header>

        <main className="flex-1 p-5 sm:p-7 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>

      {/* Create Workspace Modal */}
      {showNewWsModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <div className="bg-[#0f1623] border border-slate-700 rounded-xl w-full max-w-md p-6">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-semibold text-slate-100">Create Workspace</h2>
              <button
                onClick={() => setShowNewWsModal(false)}
                className="text-slate-400 hover:text-slate-200"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <p className="text-xs text-slate-400 mb-4">
              Each workspace provisions an isolated Hindsight memory bank for team conventions and review feedback.
            </p>
            {wsError && (
              <div className="mb-3 p-2.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300">
                {wsError}
              </div>
            )}
            <form onSubmit={handleCreateWorkspace} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">Workspace Name</label>
                <input
                  type="text"
                  required
                  value={newWsName}
                  onChange={(e) => setNewWsName(e.target.value)}
                  placeholder="e.g. Payments Engineering Team"
                  className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-indigo-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">Description</label>
                <textarea
                  rows={2}
                  value={newWsDesc}
                  onChange={(e) => setNewWsDesc(e.target.value)}
                  placeholder="Optional engineering scope..."
                  className="w-full bg-[#090d16] border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-indigo-500"
                />
              </div>
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowNewWsModal(false)}
                  className="px-3.5 py-2 rounded-lg text-xs font-medium text-slate-300 hover:bg-slate-800"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creatingWs}
                  className="px-4 py-2 rounded-lg text-xs font-medium bg-indigo-600 hover:bg-indigo-500 text-white disabled:opacity-50"
                >
                  {creatingWs ? 'Provisioning Bank...' : 'Create Workspace'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
