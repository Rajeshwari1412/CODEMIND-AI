import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { LandingPage } from '../pages/LandingPage';
import { LoginPage } from '../pages/LoginPage';
import { AuthProvider } from '../hooks/useAuth';
import { SeverityBadge, SourceTypeBadge } from '../components/ui';

describe('CodeMind AI Frontend Components & Pages', () => {
  it('renders LandingPage with tagline and Hindsight capabilities', () => {
    render(
      <MemoryRouter>
        <LandingPage />
      </MemoryRouter>
    );
    expect(screen.getByText(/Every Code Review Makes the Next One Smarter/i)).toBeInTheDocument();
    expect(screen.getByText(/Memory Replay Lab/i)).toBeInTheDocument();
  });

  it('renders LoginPage form controls', () => {
    render(
      <MemoryRouter>
        <AuthProvider>
          <LoginPage />
        </AuthProvider>
      </MemoryRouter>
    );
    expect(screen.getByText(/Sign in to CodeMind AI/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Sign In/i })).toBeInTheDocument();
  });

  it('renders SeverityBadge and SourceTypeBadge accurately', () => {
    render(
      <div>
        <SeverityBadge severity="critical" />
        <SourceTypeBadge sourceType="team_memory" />
      </div>
    );
    expect(screen.getByText('critical')).toBeInTheDocument();
    expect(screen.getByText('Hindsight Team Memory')).toBeInTheDocument();
  });
});
