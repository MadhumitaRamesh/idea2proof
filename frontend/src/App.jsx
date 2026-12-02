import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query';
import { apiClient } from './api/client';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ThemeProvider } from './context/ThemeContext';
import { ToastProvider } from './context/ToastContext';
import { AppShell } from './components/AppShell';
import { ErrorBoundary } from './components/ErrorBoundary';
import { RequireAuth, RequireRole, RequireVerified } from './components/RouteGuards';
import LandingPage from './pages/LandingPage';
import LoginPage from './pages/LoginPage';
import SignupPage from './pages/SignupPage';
import VerifyOtpPage from './pages/VerifyOtpPage';
import ForgotPasswordPage from './pages/ForgotPasswordPage';
import SettingsPage from './pages/SettingsPage';
import FounderDashboardPage from './pages/FounderDashboardPage';
import BillingPage from './pages/BillingPage';
import NotificationsPage from './pages/NotificationsPage';
import IdeaWizardPage from './pages/IdeaWizardPage';
import ExplorePage from './pages/ExplorePage';
import IdeaDetailPage from './pages/IdeaDetailPage';
import RewardsPage from './pages/RewardsPage';
import ResultsPage from './pages/ResultsPage';
import CompliancePage from './pages/CompliancePage';
import FundingHubPage from './pages/FundingHubPage';
import MockAaPage from './pages/MockAaPage';
import PartnerDashboardPage from './pages/PartnerDashboardPage';
import FounderIntrosPage from './pages/FounderIntrosPage';
import AdminConsolePage from './pages/AdminConsolePage';
import AdminLoginPage from './pages/AdminLoginPage';
import NotFoundPage from './pages/NotFoundPage';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

function ShellWrapper({ children }) {
  const { user } = useAuth();
  const notifQ = useQuery({
    queryKey: ['notifications-badge'],
    queryFn: async () => (await apiClient.get('/notifications?page=1&page_size=1')).data,
    enabled: Boolean(user),
    staleTime: 30_000,
  });

  return <AppShell unreadCount={notifQ.data?.unread_count || 0}>{children}</AppShell>;
}

export default function App() {
  const shell = (node) => <ShellWrapper>{node}</ShellWrapper>;

  return (
    <ErrorBoundary>
      <ThemeProvider>
        <QueryClientProvider client={queryClient}>
          <ToastProvider>
            <AuthProvider>
              <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
                <Routes>
                  <Route path="/" element={<LandingPage />} />
                  <Route path="/login" element={<LoginPage />} />
                  <Route path="/admin/login" element={<AdminLoginPage />} />
                  <Route path="/signup" element={<SignupPage />} />
                  <Route path="/forgot-password" element={<ForgotPasswordPage />} />
                  <Route
                    path="/verify-otp"
                    element={
                      <RequireAuth>
                        <VerifyOtpPage />
                      </RequireAuth>
                    }
                  />
                  <Route
                    path="/settings"
                    element={<RequireVerified>{shell(<SettingsPage />)}</RequireVerified>}
                  />
                  <Route
                    path="/founder"
                    element={
                      <RequireRole roles={['founder']}>
                        {shell(<FounderDashboardPage />)}
                      </RequireRole>
                    }
                  />
                  <Route
                    path="/founder/ideas/new"
                    element={
                      <RequireRole roles={['founder']}>{shell(<IdeaWizardPage />)}</RequireRole>
                    }
                  />
                  <Route
                    path="/founder/ideas/:id/results"
                    element={
                      <RequireRole roles={['founder', 'super_admin', 'moderator', 'verifier']}>
                        {shell(<ResultsPage />)}
                      </RequireRole>
                    }
                  />
                  <Route
                    path="/founder/ideas/:id/compliance"
                    element={
                      <RequireRole roles={['founder']}>{shell(<CompliancePage />)}</RequireRole>
                    }
                  />
                  <Route
                    path="/founder/ideas/:id/funding"
                    element={
                      <RequireRole roles={['founder']}>{shell(<FundingHubPage />)}</RequireRole>
                    }
                  />
                  <Route
                    path="/founder/ideas/:id/intros"
                    element={
                      <RequireRole roles={['founder']}>{shell(<FounderIntrosPage />)}</RequireRole>
                    }
                  />
                  <Route
                    path="/partner"
                    element={
                      <RequireRole roles={['partner']}>
                        {shell(<PartnerDashboardPage />)}
                      </RequireRole>
                    }
                  />
                  <Route
                    path="/admin/*"
                    element={
                      <RequireRole roles={['super_admin', 'verifier', 'moderator']}>
                        {shell(<AdminConsolePage />)}
                      </RequireRole>
                    }
                  />
                  <Route
                    path="/mock-aa"
                    element={
                      <RequireRole roles={['founder']}>
                        <MockAaPage />
                      </RequireRole>
                    }
                  />
                  <Route
                    path="/billing"
                    element={
                      <RequireRole roles={['founder']}>{shell(<BillingPage />)}</RequireRole>
                    }
                  />
                  <Route path="/explore" element={shell(<ExplorePage />)} />
                  <Route path="/ideas/:id" element={shell(<IdeaDetailPage />)} />
                  <Route
                    path="/rewards"
                    element={
                      <RequireRole roles={['voter', 'founder']}>
                        {shell(<RewardsPage />)}
                      </RequireRole>
                    }
                  />
                  <Route
                    path="/notifications"
                    element={<RequireVerified>{shell(<NotificationsPage />)}</RequireVerified>}
                  />
                  <Route path="*" element={<NotFoundPage />} />
                </Routes>
              </BrowserRouter>
            </AuthProvider>
          </ToastProvider>
        </QueryClientProvider>
      </ThemeProvider>
    </ErrorBoundary>
  );
}
