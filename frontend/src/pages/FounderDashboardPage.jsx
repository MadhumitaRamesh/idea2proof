import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { Plus, BarChart3, Shield, Landmark, Handshake } from 'lucide-react';
import { apiClient, extractErrorMessage } from '../api/client';
import { useToast } from '../context/ToastContext';
import {
  Badge,
  Button,
  Card,
  DemoBadge,
  EmptyState,
  ErrorState,
  GateJourneyTracker,
  SkeletonCard,
} from '../components/ui';

export default function FounderDashboardPage() {
  const { notify } = useToast();
  const qc = useQueryClient();

  const gatesQ = useQuery({
    queryKey: ['founder-gates'],
    queryFn: async () => (await apiClient.get('/founders/gates')).data,
  });

  const ideasQ = useQuery({
    queryKey: ['my-ideas'],
    queryFn: async () => (await apiClient.get('/ideas/mine')).data.items,
  });

  const handleSubmitDraft = async (id) => {
    try {
      await apiClient.post(`/ideas/${id}/submit`);
      notify('Idea submitted for moderation.', 'good');
      qc.invalidateQueries({ queryKey: ['my-ideas'] });
      qc.invalidateQueries({ queryKey: ['founder-gates'] });
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  const handleExtend = async (id) => {
    try {
      await apiClient.post(`/ideas/${id}/extend`, { extra_days: 7 });
      notify('Voting window extended by 7 days.', 'good');
      qc.invalidateQueries({ queryKey: ['my-ideas'] });
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  const handleClose = async (id) => {
    try {
      await apiClient.post(`/ideas/${id}/close`);
      notify('Voting closed! Checking verdict.', 'good');
      qc.invalidateQueries({ queryKey: ['my-ideas'] });
      qc.invalidateQueries({ queryKey: ['founder-gates'] });
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  if (gatesQ.isLoading || ideasQ.isLoading) {
    return (
      <div className="space-y-4">
        <SkeletonCard lines={2} />
        <SkeletonCard lines={4} />
      </div>
    );
  }

  if (gatesQ.isError) {
    return <ErrorState message={extractErrorMessage(gatesQ.error)} onRetry={gatesQ.refetch} />;
  }

  const data = gatesQ.data;
  const ideas = ideasQ.data || [];

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="nav-caps text-soft-ink">Founder Workspace</p>
          <h1 className="font-serif text-4xl mt-1">Your 6-Gate Journey</h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/founder/ideas/new">
            <Button size="sm">
              <Plus className="h-4 w-4" /> New Idea
            </Button>
          </Link>
          <Link to="/billing">
            <Button variant="secondary" size="sm">
              Plans & Billing
            </Button>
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
              Subscription: {data.active_subscription ? 'Active' : 'Inactive (required to publish)'}
            </p>
          </div>
          {!data.active_subscription && (
            <Link to="/billing">
              <Button size="sm" variant="clay">
                Activate plan
              </Button>
            </Link>
          )}
        </div>
        <GateJourneyTracker gates={data.gates || []} />
      </Card>

      <div className="space-y-4">
        <h2 className="font-serif text-3xl">Your ideas</h2>
        {!ideas.length ? (
          <EmptyState
            title="No product ideas yet"
            description="Upload 1 to 3 product variants, set a vote and pledge goal, and get real demand proof before investing in inventory."
            action={
              <Link to="/founder/ideas/new">
                <Button>Create your first idea</Button>
              </Link>
            }
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            {ideas.map((idea) => (
              <Card key={idea.id} className="space-y-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2 mb-1">
                      <Badge>{idea.category.name}</Badge>
                      <Badge
                        tone={
                          idea.state === 'live'
                            ? 'good'
                            : idea.state === 'rejected'
                              ? 'bad'
                              : 'clay'
                        }
                      >
                        {idea.state.replace(/_/g, ' ')}
                      </Badge>
                      {idea.is_demo && <DemoBadge />}
                    </div>
                    <h3 className="font-serif text-2xl">{idea.title}</h3>
                    <p className="text-xs text-soft-ink mt-0.5">
                      ₹{idea.listed_price_inr} · {idea.variants.length} variant(s) ·{' '}
                      {idea.stats.responses} votes · {idea.stats.pledges} pledges
                    </p>
                  </div>
                  {idea.stats.demand_score !== null && (
                    <div className="text-right shrink-0">
                      <p className="font-serif text-3xl text-clay">
                        {Math.round(idea.stats.demand_score)}
                      </p>
                      <p className="text-[11px] nav-caps text-soft-ink">
                        {idea.stats.verdict || 'Score'}
                      </p>
                    </div>
                  )}
                </div>

                {idea.moderation_note && (
                  <p className="text-xs rounded-xl bg-warning/10 border border-warning/30 px-3 py-2 text-ink">
                    Moderator note: {idea.moderation_note}
                  </p>
                )}

                {idea.proof_sha256 && (
                  <p className="text-[11px] font-mono text-soft-ink truncate">
                    Proof SHA-256: {idea.proof_sha256}
                  </p>
                )}

                <div className="flex flex-wrap gap-2 pt-1">
                  {(idea.state === 'draft' || idea.state === 'changes_requested') && (
                    <Button size="sm" variant="clay" onClick={() => handleSubmitDraft(idea.id)}>
                      Submit for review
                    </Button>
                  )}
                  {idea.state === 'live' && (
                    <>
                      {!idea.extended_once && (
                        <Button size="sm" variant="secondary" onClick={() => handleExtend(idea.id)}>
                          Extend +7d
                        </Button>
                      )}
                      <Button size="sm" variant="secondary" onClick={() => handleClose(idea.id)}>
                        Close early
                      </Button>
                    </>
                  )}
                  <Link to={`/founder/ideas/${idea.id}/results`}>
                    <Button size="sm" variant="secondary">
                      <BarChart3 className="h-3.5 w-3.5" /> Results & Lab
                    </Button>
                  </Link>
                  <Link to={`/founder/ideas/${idea.id}/compliance`}>
                    <Button size="sm" variant="secondary">
                      <Shield className="h-3.5 w-3.5" /> Compliance
                    </Button>
                  </Link>
                  <Link to={`/founder/ideas/${idea.id}/funding`}>
                    <Button size="sm" variant="secondary">
                      <Landmark className="h-3.5 w-3.5" /> Funding Hub
                    </Button>
                  </Link>
                  <Link to={`/founder/ideas/${idea.id}/intros`}>
                    <Button size="sm" variant="secondary">
                      <Handshake className="h-3.5 w-3.5" /> Intros
                    </Button>
                  </Link>
                </div>
              </Card>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
