import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { LoadingState } from './components/ui';
import { AuthProvider, useAuth } from './hooks/useAuth';
import { DashboardLayout } from './layouts/DashboardLayout';
import { AcceptInvitationPage } from './pages/AcceptInvitationPage';
import { AccountSettingsPage } from './pages/AccountSettingsPage';
import { AdminSetupPage } from './pages/AdminSetupPage';
import AdminUsersPage from './pages/AdminUsersPage';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { CodeReviewPage } from './pages/CodeReviewPage';
import { ConflictDetectorPage } from './pages/ConflictDetectorPage';
import { DashboardPage } from './pages/DashboardPage';
import { DecisionGraphPage } from './pages/DecisionGraphPage';
import { ForgotPasswordPage } from './pages/ForgotPasswordPage';
import { LandingPage } from './pages/LandingPage';
import { LoginPage } from './pages/LoginPage';
import { MemoryExplorerPage } from './pages/MemoryExplorerPage';
import { MemoryReplayLabPage } from './pages/MemoryReplayLabPage';
import { MistakeDnaPage } from './pages/MistakeDnaPage';
import { ProfilePage } from './pages/ProfilePage';
import { RegisterPage } from './pages/RegisterPage';
import { RepositoriesPage } from './pages/RepositoriesPage';
import { ResetPasswordPage } from './pages/ResetPasswordPage';
import { ReviewHistoryPage } from './pages/ReviewHistoryPage';
import { ReviewResultsPage } from './pages/ReviewResultsPage';
import { RiskRadarPage } from './pages/RiskRadarPage';
import { SettingsPage } from './pages/SettingsPage';
import { TeamDnaPage } from './pages/TeamDnaPage';
import { TeamMembersPage } from './pages/TeamMembersPage';
import { VerifyEmailPage } from './pages/VerifyEmailPage';

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, setupStatus, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen bg-[#090d16] flex items-center justify-center">
        <LoadingState label="Restoring session..." />
      </div>
    );
  }
  if (setupStatus && !setupStatus.admin_exists && !user) {
    return <Navigate to="/setup" replace />;
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

function AdminRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen bg-[#090d16] flex items-center justify-center">
        <LoadingState label="Checking permissions..." />
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  if (user.role !== 'admin') {
    return <Navigate to="/dashboard" replace />;
  }
  return <>{children}</>;
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/setup" element={<AdminSetupPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/verify-email" element={<VerifyEmailPage />} />
      <Route path="/accept-invitation" element={<AcceptInvitationPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />

      <Route
        element={
          <ProtectedRoute>
            <DashboardLayout />
          </ProtectedRoute>
        }
      >
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/repositories" element={<RepositoriesPage />} />
        <Route path="/review" element={<CodeReviewPage />} />
        <Route path="/reviews" element={<ReviewHistoryPage />} />
        <Route path="/reviews/:reviewId" element={<ReviewResultsPage />} />
        <Route path="/replay-lab" element={<MemoryReplayLabPage />} />
        <Route path="/team-dna" element={<TeamDnaPage />} />
        <Route path="/memory-explorer" element={<MemoryExplorerPage />} />
        <Route path="/mistake-dna" element={<MistakeDnaPage />} />
        <Route path="/decision-graph" element={<DecisionGraphPage />} />
        <Route path="/conflicts" element={<ConflictDetectorPage />} />
        <Route path="/risk-radar" element={<RiskRadarPage />} />
        <Route path="/analytics" element={<AnalyticsPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="/team" element={<TeamMembersPage />} />
        <Route
          path="/admin/users"
          element={
            <AdminRoute>
              <AdminUsersPage />
            </AdminRoute>
          }
        />
        <Route path="/profile" element={<ProfilePage />} />
        <Route path="/account-settings" element={<AccountSettingsPage />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}
