import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { SkeletonCard } from './ui';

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
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }
  return children;
}

export function RequireVerified({ children }) {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="max-w-xl mx-auto p-8">
        <SkeletonCard lines={4} />
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  if (!user.is_verified) return <Navigate to="/verify-otp" replace />;
  return children;
}

export function RequireRole({ roles, children }) {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="max-w-xl mx-auto p-8">
        <SkeletonCard lines={4} />
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  if (!user.is_verified) return <Navigate to="/verify-otp" replace />;
  if (!roles.includes(user.role)) {
    return (
      <div className="max-w-xl mx-auto p-8 text-center space-y-3">
        <h2 className="font-serif text-3xl">Access restricted</h2>
        <p className="text-sm text-soft-ink">
          Your account role ({user.role}) does not have access to this page.
        </p>
      </div>
    );
  }
  return children;
}
