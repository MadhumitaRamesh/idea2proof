import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { apiClient, registerAuthFailureHandler } from '../api/client';

const AuthContext = createContext(null);
const AUTH_CHANNEL_NAME = 'i2p_auth';
const LOGOUT_STORAGE_KEY = 'i2p_logout_event';
const ADMIN_ROLES = ['super_admin', 'verifier', 'moderator'];

export function isAdminRole(role) {
  return ADMIN_ROLES.includes(role);
}

export function getHomePathForRole(role) {
  if (role === 'founder') return '/founder';
  if (role === 'partner') return '/partner';
  if (isAdminRole(role)) return '/admin';
  return '/explore';
}

export function isPathAllowedForRole(path, role) {
  if (!path || typeof path !== 'string' || !path.startsWith('/') || path.startsWith('//')) {
    return false;
  }
  if (['/login', '/signup', '/admin/login', '/forgot-password', '/verify-otp'].includes(path)) {
    return false;
  }
  if (path.startsWith('/admin')) return isAdminRole(role);
  if (path.startsWith('/partner')) return role === 'partner';
  if (path.startsWith('/founder') || path.startsWith('/billing') || path.startsWith('/mock-aa')) {
    if (path.includes('/results') && isAdminRole(role)) return true;
    return role === 'founder';
  }
  if (path.startsWith('/rewards')) return role === 'voter' || role === 'founder';
  return true;
}

export function resolvePostLoginPath(user, requestedFrom) {
  if (!user) return '/';
  if (!user.is_verified && !isAdminRole(user.role)) {
    return '/verify-otp';
  }
  if (requestedFrom && isPathAllowedForRole(requestedFrom, user.role)) {
    return requestedFrom;
  }
  return getHomePathForRole(user.role);
}

function useOptionalQueryClient() {
  try {
    return useQueryClient();
  } catch {
    return null;
  }
}

export function AuthProvider({ children }) {
  const queryClient = useOptionalQueryClient();
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const setSession = useCallback((accessToken, userData) => {
    if (accessToken) {
      localStorage.setItem('i2p_access_token', accessToken);
    }
    setUser(userData);
  }, []);

  const clearSession = useCallback(() => {
    localStorage.removeItem('i2p_access_token');
    sessionStorage.removeItem('i2p_pending_otp');
    if (queryClient) {
      queryClient.clear();
    }
    setUser(null);
  }, [queryClient]);

  const broadcastLogout = useCallback(() => {
    const ts = String(Date.now());
    try {
      localStorage.setItem(LOGOUT_STORAGE_KEY, ts);
    } catch {
      // ignore storage errors
    }
    if (typeof window !== 'undefined' && typeof window.BroadcastChannel === 'function') {
      try {
        const ch = new window.BroadcastChannel(AUTH_CHANNEL_NAME);
        ch.postMessage({ type: 'LOGOUT', ts });
        ch.close();
      } catch {
        // ignore BroadcastChannel errors
      }
    }
  }, []);

  // Register global 401 refresh failure handler
  useEffect(() => {
    registerAuthFailureHandler(() => {
      clearSession();
    });
    return () => registerAuthFailureHandler(null);
  }, [clearSession]);

  // Listen for cross-tab logout via BroadcastChannel and storage event
  useEffect(() => {
    const onStorage = (e) => {
      if (e.key === LOGOUT_STORAGE_KEY && e.newValue) {
        clearSession();
      } else if (e.key === 'i2p_access_token' && !e.newValue) {
        clearSession();
      }
    };
    window.addEventListener('storage', onStorage);

    let channel = null;
    if (typeof window !== 'undefined' && typeof window.BroadcastChannel === 'function') {
      try {
        channel = new window.BroadcastChannel(AUTH_CHANNEL_NAME);
        channel.onmessage = (event) => {
          if (event?.data?.type === 'LOGOUT') {
            clearSession();
          }
        };
      } catch {
        channel = null;
      }
    }

    return () => {
      window.removeEventListener('storage', onStorage);
      if (channel) {
        channel.close();
      }
    };
  }, [clearSession]);

  const refreshUser = useCallback(async () => {
    const token = localStorage.getItem('i2p_access_token');
    if (!token) {
      setLoading(false);
      return null;
    }
    try {
      const res = await apiClient.get('/users/me');
      setUser(res.data.user);
      return res.data.user;
    } catch {
      try {
        const ref = await apiClient.post('/auth/refresh', null, { _skipAuthRefresh: true });
        setSession(ref.data.access_token, ref.data.user);
        return ref.data.user;
      } catch {
        clearSession();
        return null;
      }
    } finally {
      setLoading(false);
    }
  }, [clearSession, setSession]);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  const logout = useCallback(async () => {
    const wasAdmin = isAdminRole(user?.role);
    try {
      await apiClient.post('/auth/logout', null, { _skipAuthRefresh: true });
    } catch {
      // Ignore network errors on logout
    }
    clearSession();
    broadcastLogout();
    return wasAdmin ? '/admin/login' : '/login';
  }, [broadcastLogout, clearSession, user?.role]);

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        setUser,
        setSession,
        clearSession,
        refreshUser,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
