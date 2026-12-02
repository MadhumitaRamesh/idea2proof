import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { apiClient, extractErrorMessage } from '../api/client';
import { useToast } from '../context/ToastContext';
import { Badge, Button, Card, EmptyState, ErrorState, SkeletonCard } from '../components/ui';

export default function NotificationsPage() {
  const { notify } = useToast();
  const qc = useQueryClient();

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['notifications'],
    queryFn: async () => (await apiClient.get('/notifications')).data,
  });

  const markAll = async () => {
    try {
      await apiClient.post('/notifications/read-all');
      qc.invalidateQueries({ queryKey: ['notifications'] });
      notify('All notifications marked read.', 'good');
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  if (isLoading) return <SkeletonCard lines={4} />;
  if (isError) return <ErrorState message={extractErrorMessage(error)} onRetry={refetch} />;

  return (
    <div className="space-y-6">
      <div className="flex items-end justify-between gap-4">
        <div>
          <p className="nav-caps text-soft-ink">Inbox</p>
          <h1 className="font-serif text-4xl mt-1">Notifications</h1>
        </div>
        {data.unread_count > 0 && (
          <Button size="sm" variant="secondary" onClick={markAll}>
            Mark all read ({data.unread_count})
          </Button>
        )}
      </div>

      {!data.items?.length ? (
        <EmptyState
          title="All quiet here"
          description="Payment receipts, idea reviews, verdicts, document updates, and partner introductions will appear here."
        />
      ) : (
        <div className="space-y-3">
          {data.items.map((n) => (
            <Card key={n.id} className={n.is_read ? 'opacity-80' : 'border-clay/50'}>
              <div className="flex items-start justify-between gap-4">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <h3 className="font-medium text-ink">{n.title}</h3>
                    {!n.is_read && <Badge tone="clay">New</Badge>}
                  </div>
                  <p className="text-sm text-soft-ink">{n.body}</p>
                  <p className="text-xs text-soft-ink">
                    {new Date(n.created_at).toLocaleString('en-IN')}
                  </p>
                </div>
                {n.link_url && (
                  <Link to={n.link_url}>
                    <Button size="sm" variant="secondary">
                      Open
                    </Button>
                  </Link>
                )}
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
