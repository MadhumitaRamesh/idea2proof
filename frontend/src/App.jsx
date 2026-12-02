import { useEffect, useState } from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query';
import { apiClient } from './api/client';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

function HomeShell() {
  const { data, isLoading } = useQuery({
    queryKey: ['health'],
    queryFn: async () => {
      const res = await apiClient.get('/health');
      return res.data;
    },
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
        <div className="inline-flex items-center gap-2 rounded-full border border-hairline bg-surface px-4 py-2 text-xs text-soft-ink">
          <span
            className={`h-2 w-2 rounded-full ${data?.status === 'ok' ? 'bg-good' : 'bg-warning'}`}
          />
          {isLoading
            ? 'Checking platform health...'
            : `API ${data?.status || 'offline'} · DB ${data?.database || 'unknown'}`}
        </div>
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

  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <div className="min-h-screen bg-sand text-ink transition-colors duration-200">
          <button
            type="button"
            onClick={() => setDark((d) => !d)}
            aria-label="Toggle color theme"
            className="fixed bottom-4 right-4 z-50 rounded-full border border-hairline bg-surface px-3 py-1.5 text-xs nav-caps text-ink shadow-soft hover:opacity-90"
          >
            {dark ? 'Light' : 'Dark'}
          </button>
          <Routes>
            <Route path="*" element={<HomeShell />} />
          </Routes>
        </div>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
