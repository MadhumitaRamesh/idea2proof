import { useEffect, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useParams, useSearchParams } from 'react-router-dom';
import { ShieldAlert, Sparkles } from 'lucide-react';
import { apiClient, extractErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { Badge, Button, Card, DemoBadge, ErrorState, SkeletonCard } from '../components/ui';

export default function IdeaDetailPage() {
  const { id } = useParams();
  const [searchParams] = useSearchParams();
  const refCode = searchParams.get('ref') || '';
  const { user } = useAuth();
  const { notify } = useToast();
  const qc = useQueryClient();

  const ideaQ = useQuery({
    queryKey: ['idea-detail', id],
    queryFn: async () => (await apiClient.get(`/ideas/${id}`)).data.idea,
  });

  const idea = ideaQ.data;
  const [form, setForm] = useState({
    variant_id: '',
    buy_intent: 'yes',
    rating: 4,
    comment: '',
    too_cheap: '',
    bargain: '',
    getting_expensive: '',
    too_expensive: '',
    pledge_enabled: false,
    pledge_quantity: 1,
  });
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!id) return;
    apiClient.post(`/explore/${id}/view${refCode ? `?ref=${refCode}` : ''}`).catch(() => {});
  }, [id, refCode]);

  useEffect(() => {
    if (idea && !form.too_cheap) {
      const p = idea.listed_price_inr || 300;
      setForm((prev) => ({
        ...prev,
        variant_id: idea.variants?.[0]?.id || '',
        too_cheap: Math.round(p * 0.5),
        bargain: Math.round(p * 0.85),
        getting_expensive: Math.round(p * 1.15),
        too_expensive: Math.round(p * 1.45),
      }));
    }
  }, [idea, form.too_cheap]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const res = await apiClient.post('/responses', {
        idea_id: Number(id),
        variant_id: form.variant_id ? Number(form.variant_id) : null,
        buy_intent: form.buy_intent,
        rating: Number(form.rating),
        comment: form.comment || null,
        price_answers: {
          too_cheap: Number(form.too_cheap),
          bargain: Number(form.bargain),
          getting_expensive: Number(form.getting_expensive),
          too_expensive: Number(form.too_expensive),
        },
        pledge_quantity: form.pledge_enabled ? Number(form.pledge_quantity) : null,
        referral_code: refCode || null,
      });
      notify(
        res.data.updated
          ? 'Your response has been updated!'
          : `Response recorded! +${res.data.points_awarded} points earned.`,
        'good'
      );
      qc.invalidateQueries({ queryKey: ['idea-detail', id] });
      qc.invalidateQueries({ queryKey: ['rewards-dashboard'] });
    } catch (err) {
      notify(extractErrorMessage(err, 'Could not submit response.'), 'bad');
    } finally {
      setSubmitting(false);
    }
  };

  if (ideaQ.isLoading) return <SkeletonCard lines={6} />;
  if (ideaQ.isError)
    return <ErrorState message={extractErrorMessage(ideaQ.error)} onRetry={ideaQ.refetch} />;

  const wordCount = form.comment.trim() ? form.comment.trim().split(/\s+/).length : 0;

  return (
    <div className="space-y-8 max-w-4xl">
      <div className="space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <Badge>{idea.category.name}</Badge>
          <Badge tone="clay">Listed at ₹{idea.listed_price_inr}</Badge>
          <Badge tone={idea.state === 'live' ? 'good' : 'neutral'}>{idea.state}</Badge>
          {idea.is_demo && <DemoBadge />}
        </div>
        <h1 className="font-serif text-4xl sm:text-5xl">{idea.title}</h1>
        <p className="text-sm text-soft-ink">
          By {idea.founder_name} · Target cities: {(idea.target_cities || []).join(', ')} ·{' '}
          {idea.stats.responses} verified votes · {idea.stats.pledges} pledges
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <Card className="space-y-2">
          <p className="nav-caps text-soft-ink">The Problem</p>
          <p className="text-sm text-ink leading-relaxed">{idea.problem}</p>
        </Card>
        <Card className="space-y-2">
          <p className="nav-caps text-soft-ink">The Solution</p>
          <p className="text-sm text-ink leading-relaxed">{idea.solution}</p>
        </Card>
      </div>

      {/* Head to Head Variants */}
      <Card className="space-y-4">
        <h2 className="font-serif text-2xl">Compare variants head to head</h2>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          {idea.variants.map((v) => {
            const selected = String(form.variant_id) === String(v.id);
            return (
              <button
                key={v.id}
                type="button"
                onClick={() => setForm({ ...form, variant_id: v.id })}
                className={`text-left rounded-2xl border p-4 transition-all ${
                  selected
                    ? 'border-clay bg-clay/10 ring-1 ring-clay'
                    : 'border-hairline bg-sand hover:border-ink/40'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-sm">{v.name}</span>
                  <span className="text-xs font-medium text-clay">₹{v.price_inr}</span>
                </div>
                <p className="text-xs text-soft-ink mt-1.5">{v.description}</p>
              </button>
            );
          })}
        </div>
      </Card>

      {/* Response & Price Discovery Form */}
      {idea.state === 'live' && user && user.id !== idea.founder_id && user.role !== 'partner' ? (
        <Card>
          <form onSubmit={handleSubmit} className="space-y-6">
            <div className="flex items-center justify-between">
              <h2 className="font-serif text-3xl">Your honest proof</h2>
              <span className="inline-flex items-center gap-1 text-xs text-clay">
                <Sparkles className="h-3.5 w-3.5" /> +10 pts for 15+ word feedback · +20 pts for a
                pledge
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <span className="block text-xs nav-caps text-soft-ink mb-2">Would you buy?</span>
                <div className="flex gap-2">
                  {['yes', 'maybe', 'no'].map((opt) => (
                    <button
                      key={opt}
                      type="button"
                      onClick={() => setForm({ ...form, buy_intent: opt })}
                      className={`flex-1 rounded-full border py-2 text-xs uppercase tracking-wider ${
                        form.buy_intent === opt
                          ? 'bg-ink text-sand border-ink'
                          : 'bg-sand text-ink border-hairline'
                      }`}
                    >
                      {opt}
                    </button>
                  ))}
                </div>
              </div>
              <div>
                <label htmlFor="resp-rating" className="block text-xs nav-caps text-soft-ink mb-2">
                  Overall rating: {form.rating} / 5
                </label>
                <input
                  id="resp-rating"
                  type="range"
                  min={1}
                  max={5}
                  value={form.rating}
                  onChange={(e) => setForm({ ...form, rating: Number(e.target.value) })}
                  className="w-full accent-clay"
                />
              </div>
            </div>

            <div>
              <div className="flex justify-between text-xs nav-caps text-soft-ink mb-1">
                <label htmlFor="resp-comment">Optional feedback (max 500 chars)</label>
                <span>
                  {wordCount} words{' '}
                  {wordCount >= 15 ? '· Quality bonus unlocked!' : '(15+ for +10 pts)'}
                </span>
              </div>
              <textarea
                id="resp-comment"
                rows={3}
                maxLength={500}
                value={form.comment}
                onChange={(e) => setForm({ ...form, comment: e.target.value })}
                placeholder="What would make you buy this, or what feels unclear about ingredients, packaging, or price?"
                className="w-full rounded-xl border border-hairline bg-sand px-4 py-2.5 text-sm"
              />
            </div>

            <div className="space-y-2">
              <p className="text-xs nav-caps text-soft-ink">
                Four Price Discovery Questions (₹ INR, ascending order)
              </p>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                {[
                  ['too_cheap', 'Too cheap (doubt quality)'],
                  ['bargain', 'A great bargain'],
                  ['getting_expensive', 'Getting expensive'],
                  ['too_expensive', 'Too expensive to buy'],
                ].map(([key, label]) => (
                  <div key={key}>
                    <label className="block text-[11px] text-soft-ink mb-1">{label}</label>
                    <input
                      type="number"
                      min={0}
                      required
                      value={form[key]}
                      onChange={(e) => setForm({ ...form, [key]: e.target.value })}
                      className="w-full rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
                    />
                  </div>
                ))}
              </div>
            </div>

            {/* Optional Non-binding Pledge */}
            <div className="rounded-2xl border border-clay/40 bg-clay/5 p-4 space-y-3">
              <label className="flex items-center gap-2.5 text-sm font-medium cursor-pointer">
                <input
                  type="checkbox"
                  checked={form.pledge_enabled}
                  onChange={(e) => setForm({ ...form, pledge_enabled: e.target.checked })}
                />
                Promise to buy when this product launches (1 to 5 units)
              </label>
              <p className="text-xs text-soft-ink flex items-center gap-1.5">
                <ShieldAlert className="h-4 w-4 text-clay shrink-0" />
                <strong>You are promising to buy. You are not paying now.</strong> No real money
                moves for pledges in this build.
              </p>
              {form.pledge_enabled && (
                <div className="flex items-center gap-3 pt-1">
                  <label htmlFor="pledge-qty" className="text-xs nav-caps text-soft-ink">
                    Units (1–5)
                  </label>
                  <input
                    id="pledge-qty"
                    type="number"
                    min={1}
                    max={5}
                    value={form.pledge_quantity}
                    onChange={(e) => setForm({ ...form, pledge_quantity: Number(e.target.value) })}
                    className="w-20 rounded-xl border border-hairline bg-surface px-3 py-1.5 text-sm"
                  />
                  <span className="text-xs text-soft-ink">
                    Est. ₹{(form.pledge_quantity || 1) * idea.listed_price_inr} (non-binding)
                  </span>
                </div>
              )}
            </div>

            <Button type="submit" disabled={submitting} variant="clay">
              {submitting ? 'Submitting...' : 'Submit response'}
            </Button>
          </form>
        </Card>
      ) : (
        <Card className="text-sm text-soft-ink">
          {idea.state !== 'live'
            ? 'Voting has ended for this idea.'
            : user?.id === idea.founder_id
              ? 'Founders cannot respond to their own idea.'
              : 'Sign in as a verified voter or founder to share feedback and pledge.'}
        </Card>
      )}
    </div>
  );
}
