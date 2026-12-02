import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { apiClient, extractErrorMessage } from '../api/client';
import { Button, Card, ErrorState, GateJourneyTracker, SkeletonCard } from '../components/ui';

export default function FounderDashboardPage() {
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['founder-gates'],
    queryFn: async () => (await apiClient.get('/founders/gates')).data,
  });

  if (isLoading) {
    return (
      <div className="space-y-4">
        <SkeletonCard lines={2} />
        <SkeletonCard lines={4} />
      </div>
    );
  }

  if (isError) {
    return <ErrorState message={extractErrorMessage(error)} onRetry={refetch} />;
  }

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="nav-caps text-soft-ink">Founder Workspace</p>
          <h1 className="font-serif text-4xl mt-1">Your 6-Gate Journey</h1>
        </div>
        <div className="flex gap-2">
          <Link to="/settings">
            <Button variant="secondary" size="sm">
              Identity & PAN
            </Button>
          </Link>
          <Link to="/billing">
            <Button size="sm">Plans & Billing</Button>
          </Link>
        </div>
      </div>

      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-serif text-2xl">
              {data.idea_title || 'Ready to validate your first product'}
            </h2>
            <p className="text-xs text-soft-ink">
              Subscription: {data.active_subscription ? 'Active' : 'Not active yet'}
            </p>
          </div>
        </div>
        <GateJourneyTracker gates={data.gates || []} />
      </Card>
    </div>
  );
}
