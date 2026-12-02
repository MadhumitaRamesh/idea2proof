import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useParams } from 'react-router-dom';
import { Check, X } from 'lucide-react';
import { apiClient, extractErrorMessage } from '../api/client';
import { useToast } from '../context/ToastContext';
import { Badge, Button, Card, EmptyState, ErrorState, SkeletonCard } from '../components/ui';

export default function FounderIntrosPage() {
  const { id } = useParams();
  const { notify } = useToast();
  const qc = useQueryClient();
  const [replies, setReplies] = useState({});

  const introsQ = useQuery({
    queryKey: ['founder-intros', id],
    queryFn: async () =>
      (await apiClient.get(`/introductions/founder${id ? `?idea_id=${id}` : ''}`)).data.items,
  });

  const decide = async (introId, decision) => {
    try {
      await apiClient.post(`/introductions/${introId}/respond`, {
        decision,
        founder_reply: replies[introId] || '',
      });
      notify(
        decision === 'accepted'
          ? 'Introduction accepted! Your contact details have been shared with this partner.'
          : 'Introduction declined.',
        decision === 'accepted' ? 'good' : 'info'
      );
      qc.invalidateQueries({ queryKey: ['founder-intros'] });
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  if (introsQ.isLoading) return <SkeletonCard lines={4} />;
  if (introsQ.isError) return <ErrorState onRetry={introsQ.refetch} />;

  return (
    <div className="space-y-6">
      <div>
        <p className="nav-caps text-soft-ink">Founder Inbox</p>
        <h1 className="font-serif text-4xl mt-1">Partner introductions</h1>
        <p className="text-sm text-soft-ink mt-1">
          Your name and contact details remain hidden until you explicitly accept a partner request.
        </p>
      </div>

      {!introsQ.data?.length ? (
        <EmptyState
          title="No introduction requests yet"
          description="Once your Funding Readiness Score reaches 75+ and all 6 gates are passed, approved VCs and incubators can request an introduction."
        />
      ) : (
        <div className="space-y-4">
          {introsQ.data.map((i) => (
            <Card key={i.id} className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="font-serif text-2xl">{i.partner_org}</h2>
                  <p className="text-xs text-soft-ink uppercase">
                    {i.partner_type} · {i.idea_title}
                  </p>
                </div>
                <Badge
                  tone={
                    i.status === 'accepted' || i.status === 'meeting'
                      ? 'good'
                      : i.status === 'declined'
                        ? 'bad'
                        : 'warning'
                  }
                >
                  {i.status}
                </Badge>
              </div>
              <p className="text-sm text-ink rounded-2xl border border-hairline bg-sand p-3">
                &ldquo;{i.message}&rdquo;
              </p>

              {i.status === 'requested' && (
                <div className="space-y-2 pt-1">
                  <input
                    placeholder="Optional short note to partner..."
                    value={replies[i.id] || ''}
                    onChange={(e) => setReplies({ ...replies, [i.id]: e.target.value })}
                    className="w-full rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
                  />
                  <div className="flex gap-2">
                    <Button size="sm" variant="clay" onClick={() => decide(i.id, 'accepted')}>
                      <Check className="h-4 w-4" /> Accept & share contact
                    </Button>
                    <Button size="sm" variant="secondary" onClick={() => decide(i.id, 'declined')}>
                      <X className="h-4 w-4" /> Decline
                    </Button>
                  </div>
                </div>
              )}

              {i.status !== 'requested' && i.partner_contact && (
                <p className="text-xs text-soft-ink">
                  Partner contact: <strong>{i.partner_contact.name}</strong> ·{' '}
                  {i.partner_contact.email}
                </p>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
