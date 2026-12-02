import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { SkeletonCard } from './ui';
import NotAllowedPage from '../pages/NotAllowedPage';

export function RequireAuth({ children }) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="max-w-xl mx-auto p-8">
        <SkeletonCard lines={4} />
      </div>
    );
  }
  if (!user) {
    const loginPath = location.pathname.startsWith('/admin') ? '/admin/login' : '/login';
    return (
      <Navigate to={loginPath} state={{ from: location.pathname + location.search }} replace />
    );
  }
  return children;
}

export function RequireVerified({ children }) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="max-w-xl mx-auto p-8">
        <SkeletonCard lines={4} />
      </div>
    );
  }
  if (!user) {
    const loginPath = location.pathname.startsWith('/admin') ? '/admin/login' : '/login';
    return (
      <Navigate to={loginPath} state={{ from: location.pathname + location.search }} replace />
    );
  }
  if (!user.is_verified && !['super_admin', 'verifier', 'moderator'].includes(user.role)) {
    return <Navigate to="/verify-otp" replace />;
  }
  return children;
}

export function RequireRole({ roles, children }) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="max-w-xl mx-auto p-8">
        <SkeletonCard lines={4} />
      </div>
    );
  }
  if (!user) {
    const loginPath = location.pathname.startsWith('/admin') ? '/admin/login' : '/login';
    return (
      <Navigate to={loginPath} state={{ from: location.pathname + location.search }} replace />
    );
  }
  const isAdmin = ['super_admin', 'verifier', 'moderator'].includes(user.role);
  if (!user.is_verified && !isAdmin) {
    return <Navigate to="/verify-otp" replace />;
  }
  if (!roles.includes(user.role)) {
    return <NotAllowedPage />;
  }
  return children;
}
