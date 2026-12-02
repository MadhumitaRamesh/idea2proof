import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Handshake, Mail, Phone, Send } from 'lucide-react';
import { apiClient, extractErrorMessage } from '../api/client';
import { useToast } from '../context/ToastContext';
import {
  Badge,
  Button,
  Card,
  DemoBadge,
  EmptyState,
  ErrorState,
  SkeletonCard,
} from '../components/ui';

export default function PartnerDashboardPage() {
  const { notify } = useToast();
  const qc = useQueryClient();

  const [filters, setFilters] = useState({
    category: '',
    min_score: '',
    max_ticket: '',
    city: '',
  });
  const [selectedIdeaId, setSelectedIdeaId] = useState(null);
  const [message, setMessage] = useState('');

  const profileQ = useQuery({
    queryKey: ['partner-profile'],
    queryFn: async () => (await apiClient.get('/partners/profile')).data.partner,
  });

  const teasersQ = useQuery({
    queryKey: ['partner-teasers', filters],
    queryFn: async () => {
      const p = new URLSearchParams();
      if (filters.category) p.set('category', filters.category);
      if (filters.min_score) p.set('min_score', filters.min_score);
      if (filters.max_ticket) p.set('max_ticket', filters.max_ticket);
      if (filters.city) p.set('city', filters.city);
      return (await apiClient.get(`/partners/teasers?${p.toString()}`)).data;
    },
    enabled: profileQ.data?.approval_status === 'approved',
  });

  const introsQ = useQuery({
    queryKey: ['partner-intros'],
    queryFn: async () => (await apiClient.get('/introductions/partner')).data.items,
  });

  const requestIntro = async (e) => {
    e.preventDefault();
    try {
      await apiClient.post('/introductions', { idea_id: selectedIdeaId, message });
      notify('Introduction requested! Founder contact unlocks upon acceptance.', 'good');
      setSelectedIdeaId(null);
      setMessage('');
      qc.invalidateQueries({ queryKey: ['partner-teasers'] });
      qc.invalidateQueries({ queryKey: ['partner-intros'] });
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  const updateStatus = async (introId, status) => {
    try {
      await apiClient.patch(`/introductions/${introId}/status`, { status });
      notify(`Updated to ${status}.`, 'good');
      qc.invalidateQueries({ queryKey: ['partner-intros'] });
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  if (profileQ.isLoading) return <SkeletonCard lines={4} />;
  if (profileQ.isError) return <ErrorState onRetry={profileQ.refetch} />;

  const partner = profileQ.data;

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="nav-caps text-soft-ink">
            Partner Deal Flow · {partner.partner_type.toUpperCase()}
          </p>
          <h1 className="font-serif text-4xl mt-1">{partner.org_name}</h1>
          <p className="text-xs text-soft-ink mt-1">
            Idea2Proof never holds investor money and never sells shares. Anonymous teasers unlock
            only when a founder accepts your introduction.
          </p>
        </div>
        <Badge tone={partner.approval_status === 'approved' ? 'good' : 'warning'}>
          Status: {partner.approval_status}
        </Badge>
      </div>

      {partner.approval_status !== 'approved' ? (
        <EmptyState
          title="Partner approval pending"
          description="An administrator is reviewing your VC/incubator organisation details. Once approved, verified funding-ready teasers will appear here."
        />
      ) : (
        <>
          <Card className="grid grid-cols-1 sm:grid-cols-4 gap-3">
            <select
              value={filters.category}
              onChange={(e) => setFilters({ ...filters, category: e.target.value })}
              className="rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
            >
              <option value="">All categories</option>
              <option value="food-and-beverage">Food & Beverage</option>
              <option value="bakery">Bakery</option>
              <option value="cosmetics">Cosmetics</option>
              <option value="handmade-and-craft">Handmade & Craft</option>
              <option value="apparel">Apparel</option>
              <option value="electronics">Electronics</option>
            </select>
            <input
              type="number"
              placeholder="Min Demand Score (e.g. 75)"
              value={filters.min_score}
              onChange={(e) => setFilters({ ...filters, min_score: e.target.value })}
              className="rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
            />
            <input
              type="number"
              placeholder="Max funding need (₹)"
              value={filters.max_ticket}
              onChange={(e) => setFilters({ ...filters, max_ticket: e.target.value })}
              className="rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
            />
            <input
              placeholder="City (e.g. Chennai)"
              value={filters.city}
              onChange={(e) => setFilters({ ...filters, city: e.target.value })}
              className="rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
            />
          </Card>

          <div className="space-y-4">
            <h2 className="font-serif text-3xl">Anonymous funding-ready teasers</h2>
            {!teasersQ.data?.items?.length ? (
              <EmptyState
                title="No teasers match your filters"
                description="Ideas appear here once they pass all 6 gates with a Funding Readiness Score of 75+."
              />
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                {teasersQ.data.items.map((t) => (
                  <Card key={t.idea_id} className="space-y-4">
                    <div className="flex items-start justify-between">
                      <div>
                        <div className="flex flex-wrap gap-1.5 mb-1">
                          <Badge>{t.teaser_code}</Badge>
                          <Badge tone="clay">{t.category_name}</Badge>
                          {t.is_demo && <DemoBadge />}
                        </div>
                        <p className="text-sm text-soft-ink">
                          City: <strong>{t.city}</strong> · Readiness:{' '}
                          <strong>{t.funding_readiness_score}/100</strong>
                        </p>
                      </div>
                      <div className="text-right">
                        <p className="font-serif text-4xl text-good">
                          {Math.round(t.demand_score)}
                        </p>
                        <p className="text-[11px] text-soft-ink">
                          {t.score_low}–{t.score_high} ({t.confidence})
                        </p>
                      </div>
                    </div>

                    <div className="rounded-2xl border border-hairline bg-sand p-3 text-sm flex justify-between">
                      <span className="text-soft-ink">Estimated funding gap</span>
                      <strong>₹{t.funding_need_inr.toLocaleString('en-IN')}</strong>
                    </div>

                    {t.intro_status ? (
                      <Badge tone="good">Intro: {t.intro_status}</Badge>
                    ) : selectedIdeaId === t.idea_id ? (
                      <form onSubmit={requestIntro} className="space-y-2">
                        <textarea
                          rows={3}
                          maxLength={500}
                          required
                          value={message}
                          onChange={(e) => setMessage(e.target.value)}
                          placeholder="Introduce your fund or incubator and why this category fits your thesis (max 500 chars)..."
                          className="w-full rounded-xl border border-hairline bg-sand p-3 text-sm"
                        />
                        <div className="flex gap-2">
                          <Button type="submit" size="sm" variant="clay">
                            <Send className="h-3.5 w-3.5" /> Send request
                          </Button>
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() => setSelectedIdeaId(null)}
                          >
                            Cancel
                          </Button>
                        </div>
                      </form>
                    ) : (
                      <Button size="sm" onClick={() => setSelectedIdeaId(t.idea_id)}>
                        <Handshake className="h-4 w-4" /> Request introduction
                      </Button>
                    )}
                  </Card>
                ))}
              </div>
            )}
          </div>

          {/* Sent Introductions */}
          <Card className="space-y-4">
            <h2 className="font-serif text-2xl">Your introductions</h2>
            {!introsQ.data?.length ? (
              <p className="text-sm text-soft-ink">No introduction requests sent yet.</p>
            ) : (
              <div className="space-y-3">
                {introsQ.data.map((i) => (
                  <div
                    key={i.id}
                    className="rounded-2xl border border-hairline bg-sand p-4 space-y-2"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <span className="font-semibold text-sm">
                          {i.idea_title || i.teaser_code}
                        </span>{' '}
                        <span className="text-xs text-soft-ink">· {i.category_name}</span>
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
                    <p className="text-xs text-soft-ink">{i.message}</p>
                    {i.founder_contact && (
                      <div className="rounded-xl border border-good/30 bg-good/5 p-3 text-xs space-y-1">
                        <p className="font-semibold text-good">
                          Founder unlocked: {i.founder_contact.name} ({i.founder_contact.city})
                        </p>
                        <p className="flex items-center gap-3">
                          <span className="inline-flex items-center gap-1">
                            <Mail className="h-3.5 w-3.5" /> {i.founder_contact.email}
                          </span>
                          <span className="inline-flex items-center gap-1">
                            <Phone className="h-3.5 w-3.5" /> {i.founder_contact.phone}
                          </span>
                        </p>
                        {i.founder_reply && <p>Founder reply: &ldquo;{i.founder_reply}&rdquo;</p>}
                      </div>
                    )}
                    {(i.status === 'accepted' || i.status === 'meeting') && (
                      <div className="flex gap-2 pt-1">
                        {i.status === 'accepted' && (
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() => updateStatus(i.id, 'meeting')}
                          >
                            Mark meeting scheduled
                          </Button>
                        )}
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => updateStatus(i.id, 'closed')}
                        >
                          Mark closed
                        </Button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
