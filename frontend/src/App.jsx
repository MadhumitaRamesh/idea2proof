import { useEffect, useState } from 'react';
import { BrowserRouter, Link, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query';
import { apiClient } from './api/client';
import { AuthProvider } from './context/AuthContext';
import { ToastProvider } from './context/ToastContext';
import { AppShell } from './components/AppShell';
import { RequireAuth, RequireRole, RequireVerified } from './components/RouteGuards';
import { Button } from './components/ui';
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

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

function LandingStub() {
  const { data } = useQuery({
    queryKey: ['health'],
    queryFn: async () => (await apiClient.get('/health')).data,
  });

  return (
    <main className="min-h-screen bg-sand text-ink flex flex-col items-center justify-center px-6 grain-overlay">
      <div className="max-w-3xl text-center space-y-6">
        <p className="nav-caps text-soft-ink">Idea2Proof · India</p>
        <h1 className="font-serif hero-display">
          Prove it before you <span className="italic text-clay">build</span> it.
        </h1>
        <p className="text-soft-ink text-lg max-w-xl mx-auto">
          Pre-launch demand validation, pricing clarity, compliance guidance, and funding readiness
          for Indian product founders.
        </p>
        <div className="flex flex-wrap justify-center gap-3">
          <Link to="/signup">
            <Button size="lg">Test my idea</Button>
          </Link>
          <Link to="/login">
            <Button size="lg" variant="secondary">
              Sign in
            </Button>
          </Link>
        </div>
        {data && (
          <p className="text-xs text-soft-ink">
            Platform status: {data.status} · Database: {data.database}
          </p>
        )}
      </div>
    </main>
  );
}

export default function App() {
  const [dark, setDark] = useState(() => {
    const saved = localStorage.getItem('i2p_theme');
    if (saved) return saved === 'dark';
    return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
  });

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark);
    localStorage.setItem('i2p_theme', dark ? 'dark' : 'light');
  }, [dark]);

  const shell = (node) => (
    <AppShell dark={dark} onToggleDark={() => setDark((d) => !d)}>
      {node}
    </AppShell>
  );

  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <AuthProvider>
          <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
            <Routes>
              <Route path="/" element={<LandingStub />} />
              <Route path="/login" element={<LoginPage />} />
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
                  <RequireRole roles={['founder']}>{shell(<FounderDashboardPage />)}</RequireRole>
                }
              />
              <Route
                path="/founder/ideas/new"
                element={<RequireRole roles={['founder']}>{shell(<IdeaWizardPage />)}</RequireRole>}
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
                element={<RequireRole roles={['founder']}>{shell(<CompliancePage />)}</RequireRole>}
              />
              <Route
                path="/founder/ideas/:id/funding"
                element={<RequireRole roles={['founder']}>{shell(<FundingHubPage />)}</RequireRole>}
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
                  <RequireRole roles={['partner']}>{shell(<PartnerDashboardPage />)}</RequireRole>
                }
              />
              <Route
                path="/admin"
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
                element={<RequireRole roles={['founder']}>{shell(<BillingPage />)}</RequireRole>}
              />
              <Route path="/explore" element={shell(<ExplorePage />)} />
              <Route path="/ideas/:id" element={shell(<IdeaDetailPage />)} />
              <Route
                path="/rewards"
                element={
                  <RequireRole roles={['voter', 'founder']}>{shell(<RewardsPage />)}</RequireRole>
                }
              />
              <Route
                path="/notifications"
                element={<RequireVerified>{shell(<NotificationsPage />)}</RequireVerified>}
              />
              <Route path="*" element={<LandingStub />} />
            </Routes>
          </BrowserRouter>
        </AuthProvider>
      </ToastProvider>
    </QueryClientProvider>
  );
}
