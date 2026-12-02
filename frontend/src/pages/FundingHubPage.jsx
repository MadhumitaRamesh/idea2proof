import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useParams } from 'react-router-dom';
import {
  Bookmark,
  CheckCircle2,
  Download,
  ExternalLink,
  FileText,
  Landmark,
  ShieldCheck,
} from 'lucide-react';
import { apiClient, extractErrorMessage } from '../api/client';
import { useToast } from '../context/ToastContext';
import { Badge, Button, Card, ErrorState, SandboxBadge, SkeletonCard } from '../components/ui';

export default function FundingHubPage() {
  const { id } = useParams();
  const { notify } = useToast();
  const qc = useQueryClient();

  const [declaredAmt, setDeclaredAmt] = useState('50000');
  const [schemeState, setSchemeState] = useState('');
  const [schemeSearch, setSchemeSearch] = useState('');
  const [generatingPitch, setGeneratingPitch] = useState(false);

  const fundsQ = useQuery({
    queryKey: ['funds', id],
    queryFn: async () => (await apiClient.get(`/funds/ideas/${id}`)).data,
  });

  const readinessQ = useQuery({
    queryKey: ['readiness', id],
    queryFn: async () => (await apiClient.get(`/pitch/ideas/${id}/readiness`)).data,
  });

  const schemesQ = useQuery({
    queryKey: ['schemes', schemeState, schemeSearch, fundsQ.data?.latest_check?.funding_gap_inr],
    queryFn: async () => {
      const p = new URLSearchParams();
      if (schemeState) p.set('state', schemeState);
      if (schemeSearch) p.set('q', schemeSearch);
      if (fundsQ.data?.latest_check?.funding_gap_inr) {
        p.set('gap_inr', String(Math.round(fundsQ.data.latest_check.funding_gap_inr)));
      }
      return (await apiClient.get(`/schemes?${p.toString()}`)).data;
    },
  });

  const loanQ = useQuery({
    queryKey: ['loan-guide'],
    queryFn: async () => (await apiClient.get('/schemes/loan-guide')).data,
  });

  const submitSelfDeclared = async (e) => {
    e.preventDefault();
    try {
      await apiClient.post(`/funds/ideas/${id}/check`, {
        mode: 'self_declared',
        available_amount_inr: Number(declaredAmt) || 0,
      });
      notify('Available funds saved (Self declared).', 'good');
      qc.invalidateQueries({ queryKey: ['funds', id] });
      qc.invalidateQueries({ queryKey: ['readiness', id] });
      qc.invalidateQueries({ queryKey: ['founder-gates'] });
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  const generatePitch = async () => {
    setGeneratingPitch(true);
    try {
      const res = await apiClient.post(`/pitch/ideas/${id}/generate`);
      notify(
        `Pitch Pack v${res.data.pitch_pack.version} generated! Readiness: ${res.data.readiness.score}/100.`,
        'good'
      );
      qc.invalidateQueries({ queryKey: ['readiness', id] });
      qc.invalidateQueries({ queryKey: ['founder-gates'] });
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    } finally {
      setGeneratingPitch(false);
    }
  };

  const downloadPitch = async (packId, version) => {
    try {
      const res = await apiClient.get(`/pitch/${packId}/pdf`, { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }));
      const a = document.createElement('a');
      a.href = url;
      a.download = `idea2proof_pitch_v${version}.pdf`;
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  const toggleSaveScheme = async (schemeId) => {
    try {
      const res = await apiClient.post(`/schemes/${schemeId}/save?idea_id=${id}`);
      notify(res.data.saved ? 'Scheme saved.' : 'Removed from saved.', 'good');
      qc.invalidateQueries({ queryKey: ['schemes'] });
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  if (fundsQ.isLoading || readinessQ.isLoading) {
    return (
      <div className="space-y-4">
        <SkeletonCard lines={4} />
        <SkeletonCard lines={4} />
      </div>
    );
  }
  if (fundsQ.isError) return <ErrorState onRetry={fundsQ.refetch} />;

  const funds = fundsQ.data;
  const ready = readinessQ.data.readiness;
  const latestPack = readinessQ.data.latest_pitch_pack;

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="nav-caps text-soft-ink">Funds & Funding Readiness</p>
          <h1 className="font-serif text-4xl mt-1">Funding Hub</h1>
          <p className="text-sm text-soft-ink mt-1">
            Idea2Proof never holds investor money and never sells shares. Use your Pitch Pack for
            banks, schemes, and verified partner introductions.
          </p>
        </div>
        <Link to={`/founder/ideas/${id}/intros`}>
          <Button variant="secondary" size="sm">
            Partner Introductions
          </Button>
        </Link>
      </div>

      {/* Funds Check + Funding Gap */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="space-y-4">
          <div className="flex items-center justify-between gap-2">
            <h2 className="font-serif text-2xl">1. Check available funds</h2>
            {funds.latest_check && (
              <Badge tone={funds.latest_check.sandbox ? 'warning' : 'neutral'}>
                {funds.latest_check.label}
              </Badge>
            )}
          </div>

          <div className="grid grid-cols-3 gap-3 text-center">
            <div className="rounded-2xl border border-hairline bg-sand p-3">
              <p className="text-[11px] nav-caps text-soft-ink">Money Needed</p>
              <p className="font-serif text-2xl mt-1">
                ₹{Math.round(funds.needed_amount_inr || 0).toLocaleString('en-IN')}
              </p>
            </div>
            <div className="rounded-2xl border border-hairline bg-sand p-3">
              <p className="text-[11px] nav-caps text-soft-ink">Available</p>
              <p className="font-serif text-2xl text-good mt-1">
                ₹{Math.round(funds.latest_check?.available_amount_inr || 0).toLocaleString('en-IN')}
              </p>
            </div>
            <div className="rounded-2xl border border-hairline bg-sand p-3">
              <p className="text-[11px] nav-caps text-soft-ink">Funding Gap</p>
              <p className="font-serif text-2xl text-clay mt-1">
                ₹
                {Math.round(
                  funds.latest_check
                    ? funds.latest_check.funding_gap_inr
                    : funds.needed_amount_inr || 0
                ).toLocaleString('en-IN')}
              </p>
            </div>
          </div>

          <form onSubmit={submitSelfDeclared} className="flex flex-wrap gap-2 items-end">
            <div className="flex-1 min-w-[180px]">
              <label htmlFor="funds-self" className="block text-xs nav-caps text-soft-ink mb-1">
                Self-declared available capital (₹ INR)
              </label>
              <input
                id="funds-self"
                type="number"
                min={0}
                value={declaredAmt}
                onChange={(e) => setDeclaredAmt(e.target.value)}
                className="w-full rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
              />
            </div>
            <Button type="submit" size="sm">
              Save self-declared
            </Button>
          </form>

          <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-hairline">
            <div className="flex items-center gap-2 text-xs text-soft-ink">
              <SandboxBadge label="AA Sandbox" />
              <span>Or try simulated Account Aggregator consent (no raw bank data stored)</span>
            </div>
            <Link to={`/mock-aa?ideaId=${id}`}>
              <Button size="sm" variant="secondary">
                Open /mock-aa consent
              </Button>
            </Link>
          </div>
        </Card>

        {/* Funding Readiness Score & Pitch Pack */}
        <Card className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-serif text-2xl flex items-center gap-2">
              <ShieldCheck className="h-5 w-5 text-clay" /> 2. Funding Readiness & Pitch PDF
            </h2>
            <Badge tone={ready.partner_eligible ? 'good' : 'warning'}>
              {ready.score}/100 ·{' '}
              {ready.partner_eligible ? 'Partner visible' : 'Need ≥75 + all gates'}
            </Badge>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
            {Object.entries(ready.breakdown || {}).map(([k, v]) => (
              <div
                key={k}
                className="rounded-xl border border-hairline bg-sand px-3 py-2 text-xs flex items-center justify-between"
              >
                <span className="capitalize">{k.replace('_', ' ')}</span>
                <strong className={v.passed ? 'text-good' : 'text-soft-ink'}>
                  {v.earned}/{v.max}
                </strong>
              </div>
            ))}
          </div>

          <div className="flex flex-wrap gap-2 pt-2">
            <Button variant="clay" disabled={generatingPitch} onClick={generatePitch}>
              <FileText className="h-4 w-4" />
              {generatingPitch ? 'Building PDF...' : 'Generate Pitch Pack PDF'}
            </Button>
            {latestPack && (
              <Button
                variant="secondary"
                onClick={() => downloadPitch(latestPack.id, latestPack.version)}
              >
                <Download className="h-4 w-4" /> Download Pitch v{latestPack.version}
              </Button>
            )}
          </div>
        </Card>
      </div>

      {/* Matching Government Schemes */}
      <Card className="space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="font-serif text-3xl flex items-center gap-2">
              <Landmark className="h-6 w-6 text-clay" /> Matching Indian Government Schemes
            </h2>
            <p className="text-xs text-soft-ink">
              Always verify eligibility and latest dates on the official portal before applying.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <input
              placeholder="Search schemes..."
              value={schemeSearch}
              onChange={(e) => setSchemeSearch(e.target.value)}
              className="rounded-xl border border-hairline bg-sand px-3 py-1.5 text-sm"
            />
            <select
              value={schemeState}
              onChange={(e) => setSchemeState(e.target.value)}
              className="rounded-xl border border-hairline bg-sand px-3 py-1.5 text-sm"
            >
              <option value="">All states + Central</option>
              <option value="Tamil Nadu">Tamil Nadu</option>
              <option value="Karnataka">Karnataka</option>
              <option value="Kerala">Kerala</option>
              <option value="Maharashtra">Maharashtra</option>
              <option value="Gujarat">Gujarat</option>
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {(schemesQ.data?.items || []).map((s) => (
            <div
              key={s.id}
              className="rounded-2xl border border-hairline bg-sand p-4 flex flex-col justify-between space-y-3"
            >
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex gap-1.5">
                    <Badge tone={s.level === 'state' ? 'clay' : 'neutral'}>
                      {s.level === 'state' ? s.state : 'Central'}
                    </Badge>
                    <Badge>
                      ₹{(s.min_amount_inr / 100000).toFixed(1)}L – ₹
                      {(s.max_amount_inr / 100000).toFixed(0)}L
                    </Badge>
                  </div>
                  <button
                    type="button"
                    aria-label="Save scheme"
                    onClick={() => toggleSaveScheme(s.id)}
                    className={s.is_saved ? 'text-clay' : 'text-soft-ink hover:text-ink'}
                  >
                    <Bookmark className="h-4 w-4" />
                  </button>
                </div>
                <h3 className="font-serif text-xl">{s.name}</h3>
                <p className="text-xs text-soft-ink">{s.authority}</p>
                <p className="text-sm text-ink">{s.summary}</p>
                <p className="text-xs text-good">{s.benefits}</p>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-hairline">
                <span className="text-[11px] text-warning">{s.disclaimer}</span>
                <a
                  href={s.official_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 text-xs font-medium text-clay hover:underline"
                >
                  {s.cta_label} <ExternalLink className="h-3.5 w-3.5" />
                </a>
              </div>
            </div>
          ))}
        </div>
      </Card>

      {/* Step-by-step Bank Loan Guide */}
      {loanQ.data && (
        <Card className="space-y-4">
          <div>
            <h2 className="font-serif text-3xl">{loanQ.data.title}</h2>
            <p className="text-xs text-soft-ink">{loanQ.data.disclaimer}</p>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
            {loanQ.data.steps.map((st) => (
              <div
                key={st.step}
                className="rounded-2xl border border-hairline bg-sand p-4 space-y-1.5"
              >
                <p className="text-[11px] nav-caps text-clay">Step {st.step}</p>
                <p className="font-semibold text-sm">{st.title}</p>
                <p className="text-xs text-soft-ink">{st.detail}</p>
                {st.official_url && (
                  <a
                    href={st.official_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 text-xs text-clay hover:underline pt-1"
                  >
                    Official site <ExternalLink className="h-3 w-3" />
                  </a>
                )}
              </div>
            ))}
          </div>
          <div className="pt-2">
            <p className="text-xs nav-caps text-soft-ink mb-2">Standard documents to carry</p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5 text-xs">
              {loanQ.data.documents_checklist.map((doc, idx) => (
                <div key={idx} className="flex items-center gap-2">
                  <CheckCircle2 className="h-3.5 w-3.5 text-good shrink-0" />
                  <span>{doc}</span>
                </div>
              ))}
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}
