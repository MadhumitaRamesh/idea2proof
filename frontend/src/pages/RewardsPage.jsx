import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Award, Download, Gift, Ticket } from 'lucide-react';
import { apiClient, extractErrorMessage } from '../api/client';
import { useToast } from '../context/ToastContext';
import { Badge, Button, Card, ErrorState, SandboxBadge, SkeletonCard } from '../components/ui';

export default function RewardsPage() {
  const { notify } = useToast();
  const qc = useQueryClient();

  const dashQ = useQuery({
    queryKey: ['rewards-dashboard'],
    queryFn: async () => (await apiClient.get('/rewards/dashboard')).data,
  });

  const pledgesQ = useQuery({
    queryKey: ['my-pledges'],
    queryFn: async () => (await apiClient.get('/pledges/mine')).data,
  });

  const redeemPerk = async (perkId) => {
    try {
      const res = await apiClient.post(`/rewards/perks/${perkId}/redeem`);
      notify(`Perk claimed! Your code: ${res.data.claim_code}`, 'good');
      qc.invalidateQueries({ queryKey: ['rewards-dashboard'] });
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  const cancelPledge = async (pledgeId) => {
    try {
      await apiClient.post(`/pledges/${pledgeId}/cancel`);
      notify('Pledge cancelled.', 'info');
      qc.invalidateQueries({ queryKey: ['my-pledges'] });
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  const downloadCert = async () => {
    try {
      const res = await apiClient.get('/rewards/certificate/pdf', { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }));
      const a = document.createElement('a');
      a.href = url;
      a.download = 'idea2proof_certificate.pdf';
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      notify(extractErrorMessage(err), 'warning');
    }
  };

  if (dashQ.isLoading) return <SkeletonCard lines={5} />;
  if (dashQ.isError)
    return <ErrorState message={extractErrorMessage(dashQ.error)} onRetry={dashQ.refetch} />;

  const d = dashQ.data;
  const s = d.summary;

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="nav-caps text-soft-ink">Supporter Rewards</p>
          <h1 className="font-serif text-4xl mt-1">
            {s.level.name} · {s.points_balance} pts
          </h1>
          <p className="text-xs text-soft-ink mt-1">{d.notice}</p>
        </div>
        <Button
          size="sm"
          variant={s.certificate_eligible ? 'clay' : 'secondary'}
          onClick={downloadCert}
        >
          <Download className="h-4 w-4" />
          Certificate ({s.quality_responses}/25 quality votes)
        </Button>
      </div>

      {/* Stats + Badges */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Card>
          <p className="text-xs nav-caps text-soft-ink">Available Points</p>
          <p className="font-serif text-5xl mt-1">{s.points_balance}</p>
          <p className="text-xs text-soft-ink mt-1">Lifetime earned: {s.lifetime_points} pts</p>
        </Card>
        <Card>
          <p className="text-xs nav-caps text-soft-ink">Current Level</p>
          <p className="font-serif text-5xl mt-1 text-clay">{s.level.name}</p>
          <p className="text-xs text-soft-ink mt-1">
            {s.level.next_level
              ? `${s.level.points_to_next} pts to ${s.level.next_level}`
              : 'Top level reached!'}
          </p>
        </Card>
        <Card>
          <p className="text-xs nav-caps text-soft-ink">Milestones Earned</p>
          <div className="flex flex-wrap gap-2 mt-3">
            {d.badges.length ? (
              d.badges.map((b) => (
                <Badge key={b.code} tone="good">
                  <Award className="h-3 w-3" /> {b.name}
                </Badge>
              ))
            ) : (
              <p className="text-xs text-soft-ink">Vote on an idea to earn your first badge.</p>
            )}
          </div>
        </Card>
      </div>

      {/* My Pledges */}
      <Card className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-serif text-2xl">My promises to buy (Pledges)</h2>
          <SandboxBadge label="No real money moves" />
        </div>
        {!pledgesQ.data?.items?.length ? (
          <p className="text-sm text-soft-ink">No pledges yet.</p>
        ) : (
          <div className="space-y-2">
            {pledgesQ.data.items.map((p) => (
              <div
                key={p.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-hairline bg-sand px-4 py-3 text-sm"
              >
                <div>
                  <p className="font-medium">{p.idea_title}</p>
                  <p className="text-xs text-soft-ink">
                    {p.quantity} unit(s) · Est. ₹{p.total_inr}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge tone={p.status === 'charge_pending' ? 'good' : 'neutral'}>
                    {p.status}
                  </Badge>
                  {(p.status === 'pledged' || p.status === 'charge_pending') && (
                    <Button size="sm" variant="secondary" onClick={() => cancelPledge(p.id)}>
                      Cancel
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Founder Offer Codes & Perks */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="space-y-4">
          <h2 className="font-serif text-2xl flex items-center gap-2">
            <Gift className="h-5 w-5 text-clay" /> Perk catalogue
          </h2>
          <div className="space-y-3">
            {d.perks.map((perk) => (
              <div
                key={perk.id}
                className="rounded-2xl border border-hairline bg-sand p-4 flex items-center justify-between gap-4"
              >
                <div>
                  <p className="font-medium text-sm">{perk.title}</p>
                  <p className="text-xs text-soft-ink">{perk.description}</p>
                  <p className="text-xs text-clay mt-1">
                    {perk.points_cost} pts · {perk.stock} left
                  </p>
                </div>
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={s.points_balance < perk.points_cost || perk.stock <= 0}
                  onClick={() => redeemPerk(perk.id)}
                >
                  Redeem
                </Button>
              </div>
            ))}
          </div>
        </Card>

        <Card className="space-y-4">
          <h2 className="font-serif text-2xl flex items-center gap-2">
            <Ticket className="h-5 w-5 text-clay" /> Offer codes & points ledger
          </h2>
          {d.founder_offers.length > 0 && (
            <div className="space-y-2">
              <p className="text-xs nav-caps text-soft-ink">Founder supporter codes</p>
              {d.founder_offers.map((o) => (
                <div
                  key={o.id}
                  className="rounded-xl border border-good/30 bg-good/5 px-3 py-2 text-xs flex justify-between"
                >
                  <span>
                    #{o.rank_position} · {o.offer_title}
                  </span>
                  <strong className="font-mono">{o.code}</strong>
                </div>
              ))}
            </div>
          )}
          <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
            {d.ledger.map((l) => (
              <div
                key={l.id}
                className="flex items-center justify-between text-xs border-b border-hairline pb-2"
              >
                <span className="text-soft-ink">{l.note || l.event_type}</span>
                <span
                  className={l.points >= 0 ? 'text-good font-semibold' : 'text-bad font-semibold'}
                >
                  {l.points >= 0 ? `+${l.points}` : l.points} pts
                </span>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
