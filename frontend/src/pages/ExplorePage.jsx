import { useEffect, useRef, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useNavigate } from 'react-router-dom';
import { Bookmark, Grid, Layers, Search, Share2, ThumbsDown, ThumbsUp } from 'lucide-react';
import { apiClient, extractErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';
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

function IdeaVisual({ idea }) {
  const initials = (idea.title || 'IP')
    .split(' ')
    .slice(0, 2)
    .map((w) => w[0])
    .join('')
    .toUpperCase();
  if (idea.media?.length) {
    const base = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1').replace(
      '/api/v1',
      ''
    );
    return (
      <img
        src={`${base}${idea.media[0].url}`}
        alt={idea.title}
        className="w-full h-52 object-cover rounded-2xl border border-hairline"
      />
    );
  }
  return (
    <div className="w-full h-52 rounded-2xl dusk-gradient grain-overlay border border-hairline flex items-center justify-center">
      <span className="font-serif italic text-6xl text-cocoa/80">{initials}</span>
    </div>
  );
}

export default function ExplorePage() {
  const { user } = useAuth();
  const { notify } = useToast();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const touchStartX = useRef(null);

  const [viewMode, setViewMode] = useState('grid');
  const [swipeIdx, setSwipeIdx] = useState(0);
  const [filters, setFilters] = useState({
    category: '',
    city: '',
    q: '',
    max_price: '',
    sort: 'trending',
  });

  const catsQ = useQuery({
    queryKey: ['categories'],
    queryFn: async () => (await apiClient.get('/ideas/categories')).data.items,
  });

  const exploreQ = useQuery({
    queryKey: ['explore', filters],
    queryFn: async () => {
      const params = new URLSearchParams();
      if (filters.category) params.set('category', filters.category);
      if (filters.city) params.set('city', filters.city);
      if (filters.q) params.set('q', filters.q);
      if (filters.max_price) params.set('max_price', filters.max_price);
      params.set('sort', filters.sort);
      return (await apiClient.get(`/explore?${params.toString()}`)).data;
    },
  });

  const items = exploreQ.data?.items || [];
  const currentCard = items[swipeIdx % Math.max(1, items.length)];

  const toggleSave = async (ideaId) => {
    if (!user) {
      notify('Sign in to save ideas.', 'warning');
      return;
    }
    try {
      const res = await apiClient.post(`/explore/${ideaId}/save`);
      notify(res.data.saved ? 'Idea saved to your list.' : 'Removed from saved.', 'good');
      qc.invalidateQueries({ queryKey: ['explore'] });
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  const shareIdea = async (ideaId) => {
    if (!user) {
      notify('Sign in to get your personal referral link.', 'warning');
      return;
    }
    try {
      const res = await apiClient.post(`/explore/${ideaId}/share`);
      const fullUrl = `${window.location.origin}${res.data.share_path}`;
      if (navigator.clipboard) {
        await navigator.clipboard.writeText(fullUrl);
      }
      notify(
        `Referral link copied! Code: ${res.data.referral_code} (+5 pts per verified response)`,
        'good'
      );
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  useEffect(() => {
    if (viewMode !== 'swipe' || !items.length) return;
    const onKey = (e) => {
      if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
        setSwipeIdx((idx) => (idx + 1) % items.length);
      } else if (e.key.toLowerCase() === 's' && currentCard) {
        toggleSave(currentCard.id);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [viewMode, items.length, currentCard?.id]);

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="nav-caps text-soft-ink">Community Proof</p>
          <h1 className="font-serif text-4xl mt-1">Explore live ideas</h1>
          <p className="text-sm text-soft-ink mt-1">
            Vote, compare variants, answer four quick price questions, and earn community points.
          </p>
        </div>

        <div className="flex rounded-full border border-hairline bg-surface p-1">
          <button
            type="button"
            onClick={() => setViewMode('grid')}
            className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs ${
              viewMode === 'grid' ? 'bg-ink text-sand' : 'text-soft-ink'
            }`}
          >
            <Grid className="h-3.5 w-3.5" /> Grid
          </button>
          <button
            type="button"
            onClick={() => setViewMode('swipe')}
            className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs ${
              viewMode === 'swipe' ? 'bg-ink text-sand' : 'text-soft-ink'
            }`}
          >
            <Layers className="h-3.5 w-3.5" /> Swipe Deck
          </button>
        </div>
      </div>

      {/* Filters */}
      <Card className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        <div className="relative">
          <Search className="h-4 w-4 text-soft-ink absolute left-3 top-2.5" />
          <input
            aria-label="Search ideas"
            placeholder="Search products..."
            value={filters.q}
            onChange={(e) => setFilters({ ...filters, q: e.target.value })}
            className="w-full rounded-xl border border-hairline bg-sand pl-9 pr-3 py-2 text-sm"
          />
        </div>
        <select
          aria-label="Filter by category"
          value={filters.category}
          onChange={(e) => setFilters({ ...filters, category: e.target.value })}
          className="rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
        >
          <option value="">All categories</option>
          {(catsQ.data || []).map((c) => (
            <option key={c.slug} value={c.slug}>
              {c.name}
            </option>
          ))}
        </select>
        <input
          aria-label="Filter by city"
          placeholder="City (e.g. Chennai)"
          value={filters.city}
          onChange={(e) => setFilters({ ...filters, city: e.target.value })}
          className="rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
        />
        <input
          aria-label="Maximum price in INR"
          type="number"
          placeholder="Max price (₹)"
          value={filters.max_price}
          onChange={(e) => setFilters({ ...filters, max_price: e.target.value })}
          className="rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
        />
        <select
          aria-label="Sort order"
          value={filters.sort}
          onChange={(e) => setFilters({ ...filters, sort: e.target.value })}
          className="rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
        >
          <option value="trending">Trending</option>
          <option value="newest">Newest</option>
          <option value="price_asc">Price: Low to High</option>
          <option value="price_desc">Price: High to Low</option>
        </select>
      </Card>

      {exploreQ.isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
          <SkeletonCard lines={4} />
          <SkeletonCard lines={4} />
          <SkeletonCard lines={4} />
        </div>
      ) : exploreQ.isError ? (
        <ErrorState message={extractErrorMessage(exploreQ.error)} onRetry={exploreQ.refetch} />
      ) : !items.length ? (
        <EmptyState
          title="No matching live ideas right now"
          description="Try clearing your filters or check back soon as new founders launch demand tests."
          action={
            <Button
              variant="secondary"
              onClick={() =>
                setFilters({ category: '', city: '', q: '', max_price: '', sort: 'trending' })
              }
            >
              Reset filters
            </Button>
          }
        />
      ) : viewMode === 'swipe' && currentCard ? (
        <div
          className="max-w-xl mx-auto space-y-4 touch-pan-y"
          onTouchStart={(e) => {
            touchStartX.current = e.touches?.[0]?.clientX ?? null;
          }}
          onTouchEnd={(e) => {
            if (touchStartX.current === null) return;
            const endX = e.changedTouches?.[0]?.clientX ?? touchStartX.current;
            const delta = endX - touchStartX.current;
            touchStartX.current = null;
            if (delta < -60) {
              setSwipeIdx((i) => (i + 1) % items.length);
            } else if (delta > 60) {
              navigate(`/ideas/${currentCard.id}`);
            }
          }}
        >
          <Card className="space-y-4">
            <IdeaVisual idea={currentCard} />
            <div className="flex flex-wrap items-center gap-2">
              <Badge>{currentCard.category.name}</Badge>
              <Badge tone="clay">₹{currentCard.listed_price_inr}</Badge>
              {currentCard.is_demo && <DemoBadge />}
            </div>
            <h2 className="font-serif text-3xl">{currentCard.title}</h2>
            <p className="text-sm text-soft-ink line-clamp-3">{currentCard.solution}</p>
            <p className="text-xs text-soft-ink">
              {currentCard.stats.responses} votes · {currentCard.stats.pledges} pledges · Swipe or
              Keyboard: ← Pass · → Vote / Next · S Save
            </p>
            <div className="flex flex-wrap justify-between gap-2 pt-2">
              <Button
                variant="secondary"
                onClick={() => setSwipeIdx((i) => (i + 1) % items.length)}
              >
                <ThumbsDown className="h-4 w-4" /> Pass
              </Button>
              <Button variant="secondary" onClick={() => toggleSave(currentCard.id)}>
                <Bookmark className="h-4 w-4" /> {currentCard.is_saved ? 'Saved' : 'Save'}
              </Button>
              <Link to={`/ideas/${currentCard.id}`}>
                <Button variant="clay">
                  <ThumbsUp className="h-4 w-4" /> Vote & Price
                </Button>
              </Link>
            </div>
          </Card>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {items.map((idea) => (
            <Card key={idea.id} className="flex flex-col justify-between space-y-4">
              <div className="space-y-3">
                <IdeaVisual idea={idea} />
                <div className="flex flex-wrap items-center gap-1.5">
                  <Badge>{idea.category.name}</Badge>
                  <Badge tone="clay">₹{idea.listed_price_inr}</Badge>
                  {idea.is_demo && <DemoBadge />}
                </div>
                <h2 className="font-serif text-2xl leading-snug">{idea.title}</h2>
                <p className="text-sm text-soft-ink line-clamp-2">{idea.solution}</p>
                <p className="text-xs text-soft-ink">
                  {idea.stats.responses} votes · {idea.stats.pledges} pledges ·{' '}
                  {(idea.target_cities || []).slice(0, 3).join(', ')}
                </p>
              </div>

              <div className="flex items-center justify-between gap-2 pt-2 border-t border-hairline">
                <div className="flex gap-1.5">
                  <button
                    type="button"
                    aria-label="Save idea"
                    onClick={() => toggleSave(idea.id)}
                    className={`rounded-full border p-2 ${
                      idea.is_saved
                        ? 'border-clay text-clay bg-clay/10'
                        : 'border-hairline text-soft-ink hover:text-ink'
                    }`}
                  >
                    <Bookmark className="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    aria-label="Share referral link"
                    onClick={() => shareIdea(idea.id)}
                    className="rounded-full border border-hairline p-2 text-soft-ink hover:text-ink"
                  >
                    <Share2 className="h-4 w-4" />
                  </button>
                </div>
                <Link to={`/ideas/${idea.id}`}>
                  <Button size="sm">{idea.has_responded ? 'Edit vote' : 'Vote & Price'}</Button>
                </Link>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
