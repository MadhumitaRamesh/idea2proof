import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { vi } from 'vitest';
import { apiClient, registerAuthFailureHandler, _resetRefreshState } from '../api/client';
import {
  AuthProvider,
  getHomePathForRole,
  isPathAllowedForRole,
  resolvePostLoginPath,
  useAuth,
} from '../context/AuthContext';

describe('Role redirect & return-to path safety', () => {
  it('routes each role to its default home path', () => {
    expect(getHomePathForRole('founder')).toBe('/founder');
    expect(getHomePathForRole('voter')).toBe('/explore');
    expect(getHomePathForRole('partner')).toBe('/partner');
    expect(getHomePathForRole('super_admin')).toBe('/admin');
    expect(getHomePathForRole('verifier')).toBe('/admin');
    expect(getHomePathForRole('moderator')).toBe('/admin');
  });

  it('allows valid role-scoped return-to paths and rejects unauthorized or unsafe ones', () => {
    expect(isPathAllowedForRole('/founder/ideas/new', 'founder')).toBe(true);
    expect(isPathAllowedForRole('/founder/ideas/new', 'voter')).toBe(false);
    expect(isPathAllowedForRole('/admin', 'founder')).toBe(false);
    expect(isPathAllowedForRole('/admin', 'verifier')).toBe(true);
    expect(isPathAllowedForRole('//evil.example.com', 'founder')).toBe(false);
    expect(isPathAllowedForRole('/login', 'founder')).toBe(false);

    expect(resolvePostLoginPath({ role: 'founder', is_verified: true }, '/founder/ideas/new')).toBe(
      '/founder/ideas/new'
    );
    expect(resolvePostLoginPath({ role: 'voter', is_verified: true }, '/admin')).toBe('/explore');
    expect(resolvePostLoginPath({ role: 'founder', is_verified: false }, '/founder')).toBe(
      '/verify-otp'
    );
  });
});

describe('Single-flight Axios 401 refresh interceptor', () => {
  let originalAdapter;

  beforeEach(() => {
    originalAdapter = apiClient.defaults.adapter;
    localStorage.clear();
    _resetRefreshState();
    registerAuthFailureHandler(null);
  });

  afterEach(() => {
    apiClient.defaults.adapter = originalAdapter;
    registerAuthFailureHandler(null);
    _resetRefreshState();
  });

  it('runs /auth/refresh only once across concurrent 401 responses and retries all queued calls', async () => {
    localStorage.setItem('i2p_access_token', 'expired-token');
    let refreshCalls = 0;

    apiClient.defaults.adapter = async (config) => {
      if (config.url === '/auth/refresh') {
        refreshCalls += 1;
        await new Promise((r) => setTimeout(r, 25));
        return {
          status: 200,
          statusText: 'OK',
          headers: {},
          config,
          data: { access_token: 'fresh-token-123' },
        };
      }
      if (config.headers?.Authorization === 'Bearer fresh-token-123') {
        return {
          status: 200,
          statusText: 'OK',
          headers: {},
          config,
          data: { ok: true, url: config.url },
        };
      }
      const err = new Error('Unauthorized');
      err.config = config;
      err.response = { status: 401, data: { error: { code: 'UNAUTHORIZED', message: 'Expired' } } };
      throw err;
    };

    const [r1, r2, r3] = await Promise.all([
      apiClient.get('/ideas/mine'),
      apiClient.get('/founders/gates'),
      apiClient.get('/notifications'),
    ]);

    expect(refreshCalls).toBe(1);
    expect(localStorage.getItem('i2p_access_token')).toBe('fresh-token-123');
    expect(r1.data.ok).toBe(true);
    expect(r2.data.ok).toBe(true);
    expect(r3.data.ok).toBe(true);
  });

  it('clears token and invokes authFailureHandler when refresh fails', async () => {
    localStorage.setItem('i2p_access_token', 'expired-token');
    const onFail = vi.fn();
    registerAuthFailureHandler(onFail);

    apiClient.defaults.adapter = async (config) => {
      const err = new Error('Unauthorized');
      err.config = config;
      err.response = { status: 401, data: {} };
      throw err;
    };

    await expect(apiClient.get('/ideas/mine')).rejects.toThrow();
    expect(localStorage.getItem('i2p_access_token')).toBeNull();
    expect(onFail).toHaveBeenCalledTimes(1);
  });
});

function AuthProbe() {
  const { user, logout, setSession } = useAuth();
  return (
    <div>
      <p data-testid="user-email">{user ? user.email : 'anonymous'}</p>
      <button
        type="button"
        onClick={() =>
          setSession('tok-1', {
            id: 1,
            email: 'founder1@idea2proof.dev',
            role: 'founder',
            is_verified: true,
          })
        }
      >
        Sign in stub
      </button>
      <button type="button" onClick={() => logout()}>
        Sign out stub
      </button>
    </div>
  );
}

describe('AuthProvider cache clearing and cross-tab logout', () => {
  let originalAdapter;

  beforeEach(() => {
    originalAdapter = apiClient.defaults.adapter;
    localStorage.clear();
    apiClient.defaults.adapter = async (config) => ({
      status: 200,
      statusText: 'OK',
      headers: {},
      config,
      data: { ok: true },
    });
  });

  afterEach(() => {
    apiClient.defaults.adapter = originalAdapter;
  });

  it('clears QueryClient cache, removes token, and broadcasts logout event', async () => {
    const qc = new QueryClient();
    qc.setQueryData(['my-ideas'], [{ id: 99, title: 'Cached Idea' }]);
    const user = userEvent.setup();

    render(
      <QueryClientProvider client={qc}>
        <AuthProvider>
          <AuthProbe />
        </AuthProvider>
      </QueryClientProvider>
    );

    await user.click(screen.getByText('Sign in stub'));
    expect(screen.getByTestId('user-email')).toHaveTextContent('founder1@idea2proof.dev');

    await user.click(screen.getByText('Sign out stub'));
    await waitFor(() => {
      expect(screen.getByTestId('user-email')).toHaveTextContent('anonymous');
    });
    expect(localStorage.getItem('i2p_access_token')).toBeNull();
    expect(localStorage.getItem('i2p_logout_event')).toBeTruthy();
    expect(qc.getQueryData(['my-ideas'])).toBeUndefined();
  });

  it('clears active session when another tab fires a logout storage event', async () => {
    const qc = new QueryClient();
    const user = userEvent.setup();

    render(
      <QueryClientProvider client={qc}>
        <AuthProvider>
          <AuthProbe />
        </AuthProvider>
      </QueryClientProvider>
    );

    await user.click(screen.getByText('Sign in stub'));
    expect(screen.getByTestId('user-email')).toHaveTextContent('founder1@idea2proof.dev');

    // Simulate cross-tab storage event
    act(() => {
      window.dispatchEvent(
        new StorageEvent('storage', { key: 'i2p_logout_event', newValue: String(Date.now()) })
      );
    });

    await waitFor(() => {
      expect(screen.getByTestId('user-email')).toHaveTextContent('anonymous');
    });
  });
});
