import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
  },
});

const AUTH_BYPASS_PATHS = [
  '/auth/login',
  '/auth/signup',
  '/auth/refresh',
  '/auth/logout',
  '/auth/admin/login',
  '/auth/admin/verify-otp',
  '/auth/admin/resend-otp',
  '/auth/forgot-password',
  '/auth/reset-password',
];

let refreshPromise = null;
let authFailureHandler = null;

export function registerAuthFailureHandler(handler) {
  authFailureHandler = handler;
}

export function _resetRefreshState() {
  refreshPromise = null;
}

export function getDeviceId() {
  const key = 'i2p_device_id';
  let id = localStorage.getItem(key);
  if (!id) {
    id =
      typeof crypto !== 'undefined' && crypto.randomUUID
        ? crypto.randomUUID()
        : `dev-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
    localStorage.setItem(key, id);
  }
  return id;
}

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('i2p_access_token');
  if (token) {
    config.headers = config.headers || {};
    config.headers.Authorization = `Bearer ${token}`;
  }
  config.headers = config.headers || {};
  config.headers['X-Device-Id'] = getDeviceId();
  return config;
});

function shouldAttemptRefresh(error) {
  const status = error?.response?.status;
  const config = error?.config;
  if (status !== 401 || !config || config._retry || config._skipAuthRefresh) {
    return false;
  }
  const url = String(config.url || '');
  if (AUTH_BYPASS_PATHS.some((p) => url.includes(p))) {
    return false;
  }
  // Only refresh if the user actually had a session token
  return Boolean(localStorage.getItem('i2p_access_token'));
}

export async function runSingleFlightRefresh() {
  if (!refreshPromise) {
    refreshPromise = apiClient
      .post('/auth/refresh', null, { _skipAuthRefresh: true })
      .then((res) => {
        const nextToken = res?.data?.access_token;
        if (!nextToken) {
          throw new Error('Refresh did not return an access token');
        }
        localStorage.setItem('i2p_access_token', nextToken);
        return nextToken;
      })
      .finally(() => {
        refreshPromise = null;
      });
  }
  return refreshPromise;
}

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    if (!shouldAttemptRefresh(error)) {
      return Promise.reject(error);
    }

    const originalRequest = error.config;
    originalRequest._retry = true;

    try {
      const nextToken = await runSingleFlightRefresh();
      originalRequest.headers = originalRequest.headers || {};
      originalRequest.headers.Authorization = `Bearer ${nextToken}`;
      return apiClient(originalRequest);
    } catch (refreshError) {
      localStorage.removeItem('i2p_access_token');
      if (typeof authFailureHandler === 'function') {
        authFailureHandler();
      }
      return Promise.reject(refreshError);
    }
  }
);

export function extractErrorMessage(err, fallback = 'Something went wrong. Please try again.') {
  return (
    err?.response?.data?.error?.message || err?.response?.data?.detail || err?.message || fallback
  );
}
