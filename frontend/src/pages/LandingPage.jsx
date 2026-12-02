import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { motion } from 'framer-motion';
import { ArrowRight, Check, ChevronDown, Moon, ShieldCheck, Sun } from 'lucide-react';
import { apiClient } from '../api/client';
import { Badge, Button, Card } from '../components/ui';

const STEPS = [
  {
    n: '01',
    title: 'Share 1 to 3 variants',
    body: 'Upload your product problem, solution, price, and photos. A SHA-256 hash timestamps your submission.',
  },
  {
    n: '02',
    title: 'Gather honest proof',
    body: 'Verified voters choose variants, answer four price questions, leave feedback, and make non-binding promises to buy.',
  },
  {
    n: '03',
    title: 'Get a clear verdict',
    body: 'See your 0–100 Demand Score, 90% confidence range, Van Westendorp price band, and 5,000-run profit simulation.',
  },
  {
    n: '04',
    title: 'Prepare for launch & funding',
    body: 'Follow your category compliance checklist, check funding gaps, match 22+ Indian schemes, and unlock VC or incubator intros.',
  },
];

const FAQS = [
  {
    q: 'Does Idea2Proof hold investor money or sell shares?',
    a: 'No. Idea2Proof never holds investor funds and never sells equity. We only facilitate opt-in introductions after a founder accepts.',
  },
  {
    q: 'Are voter pledges real money charges?',
    a: 'No. A pledge is a non-binding promise to buy (1 to 5 units). No real money moves for pledges in this build.',
  },
  {
    q: 'Do you ask for Aadhaar?',
    a: 'Never. Idea2Proof does not collect, store, or process Aadhaar in any form. Founders verify via dual OTP and PAN (stored encrypted, shown masked).',
  },
  {
    q: 'How is the Demand Score calculated?',
    a: 'It combines five trust-weighted signals: 30% buying interest, 30% pledge rate, 15% comment sentiment, 15% price acceptance, and 10% engagement. Flagged responses get weight 0.',
  },
  {
    q: 'Are government schemes and licences official?',
    a: 'Every rule and scheme links directly to its official government portal with a last-verified date. Anything state-specific or unverified is clearly labelled "Verify on the official site".',
  },
];

function AnimatedScoreDial({ score = 82 }) {
  const radius = 84;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (score / 100) * circumference;

  return (
    <div className="relative flex items-center justify-center w-56 h-56 mx-auto">
      <svg
        className="w-56 h-56 -rotate-90"
        viewBox="0 0 200 200"
        aria-label={`Demand Score ${score} out of 100`}
      >
        <circle
          cx="100"
          cy="100"
          r={radius}
          fill="none"
          stroke="rgba(246, 242, 236, 0.14)"
          strokeWidth="12"
        />
        <motion.circle
          cx="100"
          cy="100"
          r={radius}
          fill="none"
          stroke="#B07A5B"
          strokeWidth="12"
          strokeLinecap="round"
          strokeDasharray={circumference}
          initial={{ strokeDashoffset: circumference }}
          whileInView={{ strokeDashoffset: offset }}
          viewport={{ once: true }}
          transition={{ duration: 1.2, ease: 'easeOut' }}
        />
      </svg>
      <div className="absolute text-center">
        <p className="font-serif text-6xl text-sand">{score}</p>
        <p className="nav-caps text-sand/70 mt-1">Go Verdict</p>
      </div>
    </div>
  );
}

export default function LandingPage({ dark, onToggleDark }) {
  const [openFaq, setOpenFaq] = useState(0);

  const statsQ = useQuery({
    queryKey: ['public-stats'],
    queryFn: async () => (await apiClient.get('/admin/public-stats')).data,
  });

  const plansQ = useQuery({
    queryKey: ['public-plans'],
    queryFn: async () => (await apiClient.get('/plans')).data.items,
  });

  const stats = statsQ.data;
  const plans = plansQ.data || [];

  return (
    <div className="min-h-screen bg-sand text-ink">
      {/* Pill Navigation */}
      <header className="sticky top-0 z-40 px-4 py-4">
        <nav
          aria-label="Landing navigation"
          className="max-w-[1280px] mx-auto rounded-full border border-hairline bg-sand/85 backdrop-blur-md px-5 py-2.5 flex items-center justify-between shadow-soft"
        >
          <Link to="/" className="font-serif text-2xl tracking-tight">
            Idea2<span className="italic text-clay">Proof</span>
          </Link>
          <div className="hidden md:flex items-center gap-6 nav-caps text-soft-ink">
            <a href="#how" className="hover:text-ink">
              How it works
            </a>
            <a href="#score" className="hover:text-ink">
              Demand Score
            </a>
            <a href="#pricing" className="hover:text-ink">
              Pricing
            </a>
            <a href="#faq" className="hover:text-ink">
              FAQ
            </a>
            <Link to="/explore" className="hover:text-ink">
              Explore
            </Link>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onToggleDark}
              aria-label="Toggle color theme"
              className="rounded-full border border-hairline bg-surface p-2 text-ink hover:opacity-80"
            >
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            <Link to="/login" className="hidden sm:inline-block">
              <Button size="sm" variant="ghost">
                Sign in
              </Button>
            </Link>
            <Link to="/signup">
              <Button size="sm">Test my idea</Button>
            </Link>
          </div>
        </nav>
      </header>

      {/* 1. Cinematic Hero */}
      <section className="relative overflow-hidden px-4 pt-12 pb-24 md:pt-20 md:pb-32 grain-overlay">
        {/* Soft atmospheric CSS shapes — no stock photos */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-24 -left-24 w-[420px] h-[420px] rounded-full blur-3xl opacity-50"
          style={{
            background: 'radial-gradient(circle, #DCD9F7 0%, transparent 70%)',
          }}
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute top-24 -right-24 w-[480px] h-[480px] rounded-full blur-3xl opacity-45"
          style={{
            background: 'radial-gradient(circle, #B07A5B 0%, #F1F1D9 55%, transparent 75%)',
          }}
        />

        <motion.div
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6 }}
          className="relative max-w-[1280px] mx-auto text-center space-y-8"
        >
          <p className="nav-caps text-soft-ink">
            Pre-launch demand validation & funding readiness for Indian founders
          </p>
          <h1 className="font-serif hero-display max-w-5xl mx-auto">
            Prove it before you <span className="italic text-clay">build</span> it.
          </h1>
          <p className="text-soft-ink text-lg md:text-xl max-w-2xl mx-auto">
            Test food, craft, and consumer product ideas with real Indian buyers. Get a Demand
            Score, your best price range, compliance checklists, and funding guidance before you
            invest in inventory.
          </p>
          <div className="flex flex-wrap justify-center gap-3 pt-2">
            <Link to="/signup">
              <Button size="lg">
                Test my idea <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
            <Link to="/explore">
              <Button size="lg" variant="secondary">
                Explore ideas
              </Button>
            </Link>
          </div>
        </motion.div>
      </section>

      {/* 2. Live Platform Numbers (read from API) */}
      <section className="px-4 py-12 border-y border-hairline bg-surface/50">
        <div className="max-w-[1280px] mx-auto grid grid-cols-2 md:grid-cols-5 gap-6 text-center">
          {[
            ['Ideas Tested', stats ? stats.ideas_tested : '—'],
            ['Live Now', stats ? stats.live_ideas : '—'],
            ['Verified Responses', stats ? stats.verified_responses : '—'],
            ['Non-Binding Pledges', stats ? stats.pledges_made : '—'],
            ['Approved Partners', stats ? stats.approved_partners : '—'],
          ].map(([label, val]) => (
            <div key={label}>
              <p className="font-serif text-4xl md:text-5xl text-ink">{val}</p>
              <p className="nav-caps text-soft-ink mt-1">{label}</p>
            </div>
          ))}
        </div>
      </section>

      {/* 3. How It Works in 4 Steps */}
      <section id="how" className="px-4 py-24">
        <div className="max-w-[1280px] mx-auto space-y-12">
          <div className="max-w-2xl space-y-3">
            <p className="nav-caps text-clay">How it works</p>
            <h2 className="font-serif text-4xl md:text-6xl">
              Four calm steps from kitchen table to <span className="italic">confident</span>{' '}
              launch.
            </h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            {STEPS.map((step) => (
              <Card key={step.n} className="space-y-3">
                <p className="nav-caps text-clay">{step.n}</p>
                <h3 className="font-serif text-2xl">{step.title}</h3>
                <p className="text-sm text-soft-ink">{step.body}</p>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* 4. Dark Night Cinematic Section — Demand Score */}
      <section id="score" className="bg-night text-sand px-4 py-24 grain-overlay">
        <div className="max-w-[1280px] mx-auto grid grid-cols-1 lg:grid-cols-2 gap-12 items-center">
          <div className="space-y-6">
            <p className="nav-caps text-clay">Transparent Methodology</p>
            <h2 className="font-serif text-4xl md:text-6xl uppercase tracking-tight">
              THE DEMAND <span className="italic text-clay lowercase">score</span>
            </h2>
            <p className="text-sand/80 text-base max-w-xl">
              No black-box hype. Every idea gets a 0 to 100 score, a 90% bootstrap confidence range,
              and a plain-English Go, Tweak, or Stop verdict.
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
              {[
                ['30% Buying Interest', 'Trust-weighted yes, maybe, and no votes.'],
                ['30% Pledge Rate', 'Non-binding promises to buy 1–5 units.'],
                ['15% Comment Sentiment', 'VADER tone across verified buyer notes.'],
                ['15% Price Acceptance', 'How your price compares to Van Westendorp curves.'],
                ['10% Engagement', 'Response, save, and referral share activity.'],
                ['0 Weight for Fraud', 'Multi-account or burst activity is auto-flagged.'],
              ].map(([title, desc]) => (
                <div
                  key={title}
                  className="rounded-2xl border border-sand/15 bg-sand/5 p-3.5 space-y-1"
                >
                  <p className="font-medium text-sand">{title}</p>
                  <p className="text-xs text-sand/70">{desc}</p>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-card-lg border border-sand/15 bg-sand/5 p-10 text-center space-y-6">
            <AnimatedScoreDial score={82} />
            <div className="space-y-2">
              <p className="text-sm text-sand/90">
                Sample output · 90% range <strong>77 – 87</strong> · Confidence:{' '}
                <strong>High</strong>
              </p>
              <p className="text-xs text-sand/65">
                Every score is recomputed automatically from live database responses with seeded
                300-resample bootstrapping.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* 5. Three Cards: Founders, Voters, Partners */}
      <section className="px-4 py-24 dusk-gradient">
        <div className="max-w-[1280px] mx-auto space-y-10">
          <div className="text-center max-w-2xl mx-auto space-y-2">
            <p className="nav-caps text-cocoa">Built for three roles</p>
            <h2 className="font-serif text-4xl md:text-5xl text-ink">
              One honest ecosystem for Indian consumer brands.
            </h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {[
              {
                role: 'For Founders',
                title: 'Validate before you manufacture',
                points: [
                  'Compare 1 to 3 SKU variants head to head',
                  'Price Discovery Lab & 5,000-run risk simulator',
                  'FSSAI, Udyam, GST & category compliance guide',
                  '22+ Indian government schemes & Pitch Pack PDF',
                ],
                cta: 'Start as Founder',
                to: '/signup',
              },
              {
                role: 'For Voters (Free)',
                title: 'Shape products you actually want',
                points: [
                  'Swipe or browse fresh Indian food & craft ideas',
                  'Earn points, levels, and milestone badges',
                  'Unlock launch discount codes from founders',
                  'PDF Contribution Certificate after 25 quality reviews',
                ],
                cta: 'Join Free as Voter',
                to: '/signup',
              },
              {
                role: 'For Partners (Free)',
                title: 'See proof, not empty slide decks',
                points: [
                  'Curated deal flow filtered by Demand Score & city',
                  'Only 6-gate verified, 75+ readiness startups shown',
                  'Anonymous teasers protect founder privacy first',
                  'Direct opt-in introductions — zero brokerage fees',
                ],
                cta: 'Apply as Partner',
                to: '/signup',
              },
            ].map((card) => (
              <Card key={card.role} className="flex flex-col justify-between space-y-6 bg-sand/90">
                <div className="space-y-4">
                  <p className="nav-caps text-clay">{card.role}</p>
                  <h3 className="font-serif text-3xl">{card.title}</h3>
                  <ul className="space-y-2 text-sm text-soft-ink">
                    {card.points.map((pt) => (
                      <li key={pt} className="flex items-start gap-2">
                        <Check className="h-4 w-4 text-good shrink-0 mt-0.5" />
                        <span>{pt}</span>
                      </li>
                    ))}
                  </ul>
                </div>
                <Link to={card.to}>
                  <Button variant="secondary" className="w-full">
                    {card.cta}
                  </Button>
                </Link>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* 6. Pricing from Plans API */}
      <section id="pricing" className="px-4 py-24">
        <div className="max-w-[1280px] mx-auto space-y-12">
          <div className="text-center max-w-2xl mx-auto space-y-2">
            <p className="nav-caps text-clay">Founder Plans</p>
            <h2 className="font-serif text-4xl md:text-5xl">Simple monthly pricing in INR.</h2>
            <p className="text-sm text-soft-ink">
              Voters and approved partners always join free. Founder subscriptions run in test mode
              in this build.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 max-w-4xl mx-auto">
            {plans.map((p) => (
              <Card
                key={p.id}
                className={`flex flex-col justify-between space-y-6 ${
                  p.code === 'pro' ? 'border-clay/60' : ''
                }`}
              >
                <div className="space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="font-serif text-3xl">{p.name}</h3>
                    {p.code === 'pro' && <Badge tone="clay">Most complete</Badge>}
                  </div>
                  <p className="text-sm text-soft-ink">{p.description}</p>
                  <p className="font-serif text-5xl">
                    ₹{p.price_inr}
                    <span className="font-sans text-xs text-soft-ink">
                      {' '}
                      / {p.billing_days} days
                    </span>
                  </p>
                  <ul className="space-y-2 text-sm">
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-good" />
                      {p.max_active_ideas} active idea(s) · up to {p.max_variants} variants
                    </li>
                    {Object.entries(p.features || {})
                      .filter(([, on]) => on)
                      .map(([feat]) => (
                        <li key={feat} className="flex items-center gap-2 capitalize">
                          <Check className="h-4 w-4 text-good" />
                          {feat.replace(/_/g, ' ')}
                        </li>
                      ))}
                  </ul>
                </div>
                <Link to="/signup">
                  <Button variant={p.code === 'pro' ? 'clay' : 'primary'} className="w-full">
                    Choose {p.name}
                  </Button>
                </Link>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* 7. Honest FAQ */}
      <section id="faq" className="px-4 py-24 border-t border-hairline bg-surface/40">
        <div className="max-w-3xl mx-auto space-y-8">
          <div className="text-center space-y-2">
            <p className="nav-caps text-clay">Honest Answers</p>
            <h2 className="font-serif text-4xl md:text-5xl">Frequently asked questions</h2>
          </div>

          <div className="space-y-3">
            {FAQS.map((item, idx) => {
              const isOpen = openFaq === idx;
              return (
                <div key={item.q} className="rounded-2xl border border-hairline bg-sand">
                  <button
                    type="button"
                    aria-expanded={isOpen}
                    onClick={() => setOpenFaq(isOpen ? -1 : idx)}
                    className="w-full px-5 py-4 flex items-center justify-between text-left font-medium text-sm"
                  >
                    <span>{item.q}</span>
                    <ChevronDown
                      className={`h-4 w-4 text-soft-ink transition-transform ${
                        isOpen ? 'rotate-180' : ''
                      }`}
                    />
                  </button>
                  {isOpen && (
                    <div className="px-5 pb-4 text-sm text-soft-ink leading-relaxed">{item.a}</div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* 8. Footer with clear legal note */}
      <footer className="px-4 py-12 border-t border-hairline bg-sand">
        <div className="max-w-[1280px] mx-auto flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
          <div className="space-y-2 max-w-xl">
            <p className="font-serif text-2xl">
              Idea2<span className="italic text-clay">Proof</span>
            </p>
            <p className="text-xs text-soft-ink leading-relaxed flex items-start gap-2">
              <ShieldCheck className="h-4 w-4 text-good shrink-0 mt-0.5" />
              <span>
                Legal notice: Idea2Proof is a demand validation and startup guidance tool. It never
                holds investor money, never sells equity shares, and never collects Aadhaar. Pledges
                are non-binding promises to buy. Verify all government schemes and licences on
                official portals before applying.
              </span>
            </p>
          </div>
          <div className="flex flex-wrap gap-4 text-xs nav-caps text-soft-ink">
            <Link to="/explore" className="hover:text-ink">
              Explore
            </Link>
            <Link to="/login" className="hover:text-ink">
              Sign in
            </Link>
            <Link to="/signup" className="hover:text-ink">
              Sign up
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
