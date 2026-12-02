import { Link } from 'react-router-dom';
import { ShieldOff } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { Button, Card } from '../components/ui';

export function getHomePathForRole(role) {
  if (role === 'founder') return '/founder';
  if (role === 'partner') return '/partner';
  if (['super_admin', 'verifier', 'moderator'].includes(role)) return '/admin';
  return '/explore';
}

export default function NotAllowedPage({ message }) {
  const { user } = useAuth();
  const homePath = user ? getHomePathForRole(user.role) : '/';

  return (
    <div className="min-h-[70vh] flex items-center justify-center px-4 py-12">
      <Card className="max-w-md w-full text-center space-y-4 py-10">
        <div className="mx-auto h-12 w-12 rounded-full border border-bad/30 bg-bad/10 flex items-center justify-center text-bad">
          <ShieldOff className="h-6 w-6" />
        </div>
        <p className="nav-caps text-bad">403 · Not Allowed</p>
        <h1 className="font-serif text-4xl text-ink">Access not allowed</h1>
        <p className="text-sm text-soft-ink">
          {message ||
            `Your current account role (${user?.role?.replace('_', ' ') || 'guest'}) does not have permission to view this page.`}
        </p>
        <div className="flex flex-wrap justify-center gap-2 pt-2">
          <Link to={homePath}>
            <Button>Go to my workspace</Button>
          </Link>
          <Link to="/">
            <Button variant="secondary">Back to home</Button>
          </Link>
        </div>
      </Card>
    </div>
  );
}
