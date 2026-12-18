import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { AnalyticsPage } from '../pages/AnalyticsPage';
import { CodeReviewPage } from '../pages/CodeReviewPage';
import { MemoryReplayLabPage } from '../pages/MemoryReplayLabPage';
import { RepositoriesPage } from '../pages/RepositoriesPage';
import type { User, Workspace } from '../types';

const mockUseAuth = vi.fn();
const mockApiRequest = vi.fn();

vi.mock('../hooks/useAuth', () => ({
  useAuth: () => mockUseAuth(),
}));

vi.mock('../services/api', () => ({
  apiRequest: (...args: unknown[]) => mockApiRequest(...args),
}));

const BASE_WORKSPACE: Workspace = {
  id: 'ws-1',
  name: 'Core Engineering',
  description: 'Primary team workspace',
  hindsight_bank_id: 'bank-core',
  created_at: '2026-01-01T00:00:00Z',
  role: 'viewer',
};

function makeAuthState(role: User['role'], permissions: string[]) {
  return {
    user: {
      id: 'user-1',
      name: 'Test Member',
      email: 'member@codemind.dev',
      role,
      is_active: true,
      is_verified: true,
      created_at: '2026-01-01T00:00:00Z',
    } as User,
    permissions,
    setupStatus: { admin_exists: true, allow_public_registration: true },
    workspaces: [{ ...BASE_WORKSPACE, role }],
    activeWorkspace: { ...BASE_WORKSPACE, role },
    loading: false,
    hasPermission: (perm: string) => role === 'admin' || permissions.includes(perm),
    setActiveWorkspaceId: vi.fn(),
    refreshSetupStatus: vi.fn(),
    refreshSession: vi.fn(),
    refreshWorkspaces: vi.fn(),
    setupAdmin: vi.fn(),
    login: vi.fn(),
    register: vi.fn(),
    logout: vi.fn(),
  };
}

describe('Phase 7 Frontend RBAC Integration', () => {
  beforeEach(() => {
    mockUseAuth.mockReset();
    mockApiRequest.mockReset();
    mockApiRequest.mockResolvedValue([]);
  });

  it('hides User Management and Code Review in DashboardLayout for Viewer, shows both for Admin', () => {
    mockUseAuth.mockReturnValue(
      makeAuthState('viewer', ['team_dna:read', 'memory:read', 'reviews:read', 'reports:read'])
    );
    const { unmount } = render(
      <MemoryRouter>
        <DashboardLayout />
      </MemoryRouter>
    );
    expect(screen.queryByText('User Management')).not.toBeInTheDocument();
    expect(screen.queryByText('Code Review')).not.toBeInTheDocument();
    expect(screen.getByText('Review History')).toBeInTheDocument();
    unmount();

    mockUseAuth.mockReturnValue(makeAuthState('admin', []));
    render(
      <MemoryRouter>
        <DashboardLayout />
      </MemoryRouter>
    );
    expect(screen.getByText('User Management')).toBeInTheDocument();
    expect(screen.getByText('Code Review')).toBeInTheDocument();
  });

  it('renders RepositoriesPage read-only for Viewer and writable for Team Lead', async () => {
    mockUseAuth.mockReturnValue(makeAuthState('viewer', ['reviews:read', 'reports:read']));
    const { unmount } = render(
      <MemoryRouter>
        <RepositoriesPage />
      </MemoryRouter>
    );
    await waitFor(() => expect(mockApiRequest).toHaveBeenCalled());
    expect(screen.getByText(/Read-Only Repository Directory/i)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Add Repository/i })).not.toBeInTheDocument();
    unmount();

    mockUseAuth.mockReturnValue(makeAuthState('team_lead', ['projects:manage', 'reviews:read']));
    render(
      <MemoryRouter>
        <RepositoriesPage />
      </MemoryRouter>
    );
    await waitFor(() => expect(screen.getByRole('button', { name: /Add Repository/i })).toBeInTheDocument());
  });

  it('blocks CodeReviewPage submission UI for Viewer', () => {
    mockUseAuth.mockReturnValue(makeAuthState('viewer', ['reviews:read']));
    render(
      <MemoryRouter>
        <CodeReviewPage />
      </MemoryRouter>
    );
    expect(screen.getByText(/Read-Only Access/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /View Review History/i })).toBeInTheDocument();
  });

  it('gates Run Replay Comparison on replay:run in MemoryReplayLabPage', async () => {
    mockUseAuth.mockReturnValue(makeAuthState('viewer', ['reviews:read']));
    const { unmount } = render(
      <MemoryRouter>
        <MemoryReplayLabPage />
      </MemoryRouter>
    );
    await waitFor(() => expect(mockApiRequest).toHaveBeenCalled());
    expect(screen.getByText(/Read-Only Replay Viewer/i)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Run Replay Comparison/i })).not.toBeInTheDocument();
    unmount();

    mockUseAuth.mockReturnValue(makeAuthState('developer', ['reviews:read', 'replay:run']));
    render(
      <MemoryRouter>
        <MemoryReplayLabPage />
      </MemoryRouter>
    );
    await waitFor(() =>
      expect(screen.getByRole('button', { name: /Run Replay Comparison/i })).toBeInTheDocument()
    );
  });

  it('skips /analytics/audit-logs fetch for Developer without team_activity:read', async () => {
    mockApiRequest.mockResolvedValue({ trends: [] });
    mockUseAuth.mockReturnValue(makeAuthState('developer', ['reports:read', 'reviews:read']));
    render(
      <MemoryRouter>
        <AnalyticsPage />
      </MemoryRouter>
    );

    await waitFor(() =>
      expect(screen.getByText(/Audit Log Trail \(Restricted\)/i)).toBeInTheDocument()
    );
    expect(mockApiRequest).toHaveBeenCalledTimes(1);
    expect(mockApiRequest).toHaveBeenCalledWith('/analytics/review-trends?workspace_id=ws-1');
  });
});
