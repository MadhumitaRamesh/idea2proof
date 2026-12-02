import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiClient } from '../api/client';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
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
    setUser(null);
  }, []);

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
        const ref = await apiClient.post('/auth/refresh');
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
    try {
      await apiClient.post('/auth/logout');
    } catch {
      // Ignore network errors on logout
    }
    clearSession();
  }, [clearSession]);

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
