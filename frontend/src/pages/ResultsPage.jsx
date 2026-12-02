import { useEffect, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useParams } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Calculator, RefreshCw, Shield, Sliders, TrendingUp } from 'lucide-react';
import { apiClient, extractErrorMessage } from '../api/client';
import { useToast } from '../context/ToastContext';
import { Badge, Button, Card, ErrorState, SkeletonCard } from '../components/ui';

export default function ResultsPage() {
  const { id } = useParams();
  const { notify } = useToast();
  const qc = useQueryClient();

  const resultsQ = useQuery({
    queryKey: ['idea-results', id],
    queryFn: async () => (await apiClient.get(`/results/${id}`)).data,
  });

  const finQ = useQuery({
    queryKey: ['idea-financials', id],
    queryFn: async () => (await apiClient.get(`/financials/${id}`)).data,
  });

  const [finForm, setFinForm] = useState({
    unit_ingredients_inr: 70,
    unit_packaging_inr: 30,
    unit_labour_inr: 20,
    unit_transport_inr: 45,
    setup_equipment_inr: 45000,
    setup_licences_inr: 12000,
    setup_design_inr: 8000,
    setup_marketing_inr: 15000,
    selling_price_inr: 350,
    first_batch_units: 250,
    safety_buffer_pct: 20,
    monthly_sales_estimate: 120,
    reach_estimate: 2500,
  });

  const [simForm, setSimForm] = useState({
    loss_threshold_inr: 15000,
    tri_low: 0.2,
    tri_mode: 0.35,
    tri_high: 0.5,
  });
  const [simResult, setSimResult] = useState(null);
  const [simRunning, setSimRunning] = useState(false);

  useEffect(() => {
    if (finQ.data?.plan) {
      setFinForm({
        unit_ingredients_inr: finQ.data.plan.unit_ingredients_inr,
        unit_packaging_inr: finQ.data.plan.unit_packaging_inr,
        unit_labour_inr: finQ.data.plan.unit_labour_inr,
        unit_transport_inr: finQ.data.plan.unit_transport_inr,
        setup_equipment_inr: finQ.data.plan.setup_equipment_inr,
        setup_licences_inr: finQ.data.plan.setup_licences_inr,
        setup_design_inr: finQ.data.plan.setup_design_inr,
        setup_marketing_inr: finQ.data.plan.setup_marketing_inr,
        selling_price_inr: finQ.data.plan.selling_price_inr,
        first_batch_units: finQ.data.plan.first_batch_units,
        safety_buffer_pct: finQ.data.plan.safety_buffer_pct,
        monthly_sales_estimate: finQ.data.plan.monthly_sales_estimate,
        reach_estimate: finQ.data.plan.reach_estimate,
      });
    } else if (finQ.data?.suggested_selling_price_inr) {
      setFinForm((prev) => ({
        ...prev,
        selling_price_inr: Math.round(finQ.data.suggested_selling_price_inr),
      }));
    }
  }, [finQ.data]);

  useEffect(() => {
    if (resultsQ.data?.saved_risk_simulation) {
      setSimResult(resultsQ.data.saved_risk_simulation);
    }
  }, [resultsQ.data]);

  const recompute = async () => {
    try {
      await apiClient.get(`/results/${id}?recompute=true`);
      qc.invalidateQueries({ queryKey: ['idea-results', id] });
      notify('Demand Score & Price Lab recomputed.', 'good');
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  const saveFinancials = async (e) => {
    e.preventDefault();
    try {
      const payload = Object.fromEntries(
        Object.entries(finForm).map(([k, v]) => [k, Number(v) || 0])
      );
      await apiClient.put(`/financials/${id}`, payload);
      qc.invalidateQueries({ queryKey: ['idea-financials', id] });
      qc.invalidateQueries({ queryKey: ['founder-gates'] });
      notify('Financial plan & break-even saved.', 'good');
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  const runSimulation = async () => {
    setSimRunning(true);
    try {
      const unitCost =
        Number(finForm.unit_ingredients_inr) +
        Number(finForm.unit_packaging_inr) +
        Number(finForm.unit_labour_inr) +
        Number(finForm.unit_transport_inr);
      const fixedCost =
        Number(finForm.setup_equipment_inr) +
        Number(finForm.setup_licences_inr) +
        Number(finForm.setup_design_inr) +
        Number(finForm.setup_marketing_inr);
      const res = await apiClient.post(`/results/${id}/simulate`, {
        first_batch_units: Number(finForm.first_batch_units),
        selling_price_inr: Number(finForm.selling_price_inr),
        variable_cost_inr: unitCost,
        fixed_cost_inr: fixedCost,
        reach: Number(finForm.reach_estimate),
        loss_threshold_inr: Number(simForm.loss_threshold_inr),
        tri_low: Number(simForm.tri_low),
        tri_mode: Number(simForm.tri_mode),
        tri_high: Number(simForm.tri_high),
      });
      setSimResult(res.data.simulation);
      notify('5,000-run risk simulation completed.', 'good');
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    } finally {
      setSimRunning(false);
    }
  };

  if (resultsQ.isLoading || finQ.isLoading) {
    return (
      <div className="space-y-4">
        <SkeletonCard lines={4} />
        <SkeletonCard lines={5} />
      </div>
    );
  }
  if (resultsQ.isError) {
    return <ErrorState message={extractErrorMessage(resultsQ.error)} onRetry={resultsQ.refetch} />;
  }

  const snap = resultsQ.data.snapshot;
  const themes = resultsQ.data.comment_themes || [];
  const priceLab = snap.price_lab || {};
  const savedPlan = finQ.data?.plan;

  const componentChartData = [
    { name: 'Interest', value: snap.components.interest },
    { name: 'Pledge', value: snap.components.pledge },
    { name: 'Sentiment', value: snap.components.sentiment },
    { name: 'Price Accept', value: snap.components.price_accept },
    { name: 'Engagement', value: snap.components.engagement },
  ];

  const verdictTone = snap.verdict === 'Go' ? 'good' : snap.verdict === 'Stop' ? 'bad' : 'warning';

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="nav-caps text-soft-ink">Validation Results & Labs</p>
          <h1 className="font-serif text-4xl mt-1">{resultsQ.data.idea_title}</h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="secondary" onClick={recompute}>
            <RefreshCw className="h-3.5 w-3.5" /> Recompute
          </Button>
          {snap.verdict === 'Go' && (
            <Link to={`/founder/ideas/${id}/compliance`}>
              <Button size="sm" variant="clay">
                <Shield className="h-3.5 w-3.5" /> Next: Compliance Guide
              </Button>
            </Link>
          )}
        </div>
      </div>

      {/* Top Verdict + Score Summary */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="rounded-card border border-night-border bg-night text-night-text p-6 shadow-soft space-y-4">
          <div className="flex items-center justify-between">
            <span className="nav-caps text-night-muted">Demand Score</span>
            <Badge tone={verdictTone} className="!bg-surface">
              {snap.verdict}
            </Badge>
          </div>
          <div className="flex items-baseline gap-3">
            <span className="font-serif text-7xl text-night-text">
              {Math.round(snap.demand_score)}
            </span>
            <span className="text-sm text-night-muted">/ 100</span>
          </div>
          <p className="text-xs text-night-muted">
            90% confidence range: <strong className="text-night-text">{snap.score_low}</strong> to{' '}
            <strong className="text-night-text">{snap.score_high}</strong> · Confidence:{' '}
            <strong className="text-night-text">{snap.confidence}</strong> (n_eff = {snap.n_eff},
            total = {snap.n_total})
          </p>
          {snap.sentiment_note && (
            <p className="text-xs text-night-accent">Note: {snap.sentiment_note}</p>
          )}
        </div>

        <Card className="lg:col-span-2 space-y-4">
          <h2 className="font-serif text-2xl">Five-part score breakdown</h2>
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={componentChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                <XAxis
                  dataKey="name"
                  tick={{ fill: 'var(--text-muted)', fontSize: 12 }}
                  stroke="var(--border)"
                />
                <YAxis
                  domain={[0, 100]}
                  tick={{ fill: 'var(--text-muted)', fontSize: 12 }}
                  stroke="var(--border)"
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: 'var(--surface)',
                    borderColor: 'var(--border)',
                    color: 'var(--text)',
                    borderRadius: '12px',
                  }}
                  itemStyle={{ color: 'var(--text)' }}
                  labelStyle={{ color: 'var(--text-muted)' }}
                />
                <Bar dataKey="value" fill="var(--accent)" radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Reasons, Suggestions & Variant Winner */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="space-y-3">
          <h3 className="font-serif text-2xl">Why this verdict</h3>
          <div>
            <p className="text-xs nav-caps text-good mb-1">Strongest signals</p>
            <ul className="space-y-1 text-sm text-ink">
              {(snap.reasons?.strongest || []).map((r, i) => (
                <li key={i}>• {r}</li>
              ))}
            </ul>
          </div>
          <div>
            <p className="text-xs nav-caps text-bad mb-1">Weakest signals</p>
            <ul className="space-y-1 text-sm text-soft-ink">
              {(snap.reasons?.weakest || []).map((r, i) => (
                <li key={i}>• {r}</li>
              ))}
            </ul>
          </div>
        </Card>

        <Card className="space-y-3">
          <h3 className="font-serif text-2xl">Actionable suggestions</h3>
          <ul className="space-y-2 text-sm text-ink">
            {(snap.suggestions || []).map((s, i) => (
              <li key={i} className="rounded-xl border border-hairline bg-sand px-3 py-2">
                {s}
              </li>
            ))}
          </ul>
        </Card>

        <Card className="space-y-3">
          <h3 className="font-serif text-2xl">Variant winner</h3>
          <Badge tone={snap.variant_winner?.status === 'winner' ? 'good' : 'neutral'}>
            {snap.variant_winner?.status === 'winner'
              ? `Winner: ${snap.variant_winner.winner_name} (+${snap.variant_winner.lead_points} pts)`
              : snap.variant_winner?.status || 'too close to call'}
          </Badge>
          <div className="space-y-2 pt-1">
            {(snap.variant_winner?.shares || []).map((v) => (
              <div key={v.variant_id} className="space-y-1">
                <div className="flex justify-between text-xs">
                  <span>{v.name}</span>
                  <strong>{v.share_pct}%</strong>
                </div>
                <div className="h-2 rounded-full bg-hairline overflow-hidden">
                  <div
                    className="h-full bg-clay rounded-full"
                    style={{ width: `${v.share_pct}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
          {themes.length > 0 && (
            <div className="pt-3 border-t border-hairline">
              <p className="text-xs nav-caps text-soft-ink mb-2">Top comment themes</p>
              <div className="flex flex-wrap gap-1.5">
                {themes.map((t) => (
                  <Badge
                    key={t.bigram}
                    tone={
                      t.avg_sentiment >= 0.1 ? 'good' : t.avg_sentiment <= -0.1 ? 'bad' : 'neutral'
                    }
                  >
                    {t.bigram} ({t.count})
                  </Badge>
                ))}
              </div>
            </div>
          )}
        </Card>
      </div>

      {/* Price Discovery Lab */}
      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-serif text-3xl">Price Discovery Lab (Van Westendorp)</h2>
            <p className="text-xs text-soft-ink">
              Listed price: ₹{resultsQ.data.listed_price_inr} · Based on {priceLab.sample_size || 0}{' '}
              price responses
            </p>
          </div>
          {priceLab.best_range && (
            <div className="flex flex-wrap gap-2">
              <Badge tone="good">
                Best range: ₹{Math.round(priceLab.pmc)} – ₹{Math.round(priceLab.pme)}
              </Badge>
              <Badge tone="clay">Optimal (OPP): ₹{Math.round(priceLab.opp)}</Badge>
              <Badge>Indifference (IPP): ₹{Math.round(priceLab.ipp)}</Badge>
            </div>
          )}
        </div>
        {priceLab.curves?.length > 0 ? (
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={priceLab.curves}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                <XAxis
                  dataKey="price"
                  tickFormatter={(v) => `₹${v}`}
                  tick={{ fill: 'var(--text-muted)', fontSize: 11 }}
                  stroke="var(--border)"
                />
                <YAxis
                  unit="%"
                  domain={[0, 100]}
                  tick={{ fill: 'var(--text-muted)', fontSize: 11 }}
                  stroke="var(--border)"
                />
                <Tooltip
                  formatter={(val) => `${val}%`}
                  labelFormatter={(l) => `₹${l}`}
                  contentStyle={{
                    backgroundColor: 'var(--surface)',
                    borderColor: 'var(--border)',
                    color: 'var(--text)',
                    borderRadius: '12px',
                  }}
                  itemStyle={{ color: 'var(--text)' }}
                  labelStyle={{ color: 'var(--text-muted)' }}
                />
                <Legend wrapperStyle={{ color: 'var(--text-muted)', fontSize: 12 }} />
                <Line
                  type="monotone"
                  dataKey="too_cheap"
                  name="Too Cheap"
                  stroke="var(--text-muted)"
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="bargain"
                  name="Bargain"
                  stroke="var(--success)"
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="getting_expensive"
                  name="Getting Expensive"
                  stroke="var(--accent)"
                  strokeWidth={2.5}
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="too_expensive"
                  name="Too Expensive"
                  stroke="var(--danger)"
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <p className="text-sm text-soft-ink">
            Collect voter responses to plot Van Westendorp curves.
          </p>
        )}
      </Card>

      {/* Financial Estimator + Break Even */}
      <Card className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-serif text-3xl flex items-center gap-2">
              <Calculator className="h-6 w-6 text-clay" /> Financial Estimator & Break-even
            </h2>
            <p className="text-xs text-soft-ink">
              Benchmarks below are marked &ldquo;Sample estimate, replace with real quotes&rdquo;.
            </p>
          </div>
          {savedPlan && (
            <Badge tone="good">
              Total Needed (incl. buffer): ₹
              {Math.round(savedPlan.total_needed_inr).toLocaleString('en-IN')}
            </Badge>
          )}
        </div>

        <form onSubmit={saveFinancials} className="space-y-4">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {[
              ['unit_ingredients_inr', 'Ingredients / Materials (₹/u)'],
              ['unit_packaging_inr', 'Packaging (₹/u)'],
              ['unit_labour_inr', 'Labour (₹/u)'],
              ['unit_transport_inr', 'Transport (₹/u)'],
              ['setup_equipment_inr', 'Equipment / Deposit (₹)'],
              ['setup_licences_inr', 'Licences (₹)'],
              ['setup_design_inr', 'Design & Branding (₹)'],
              ['setup_marketing_inr', 'Launch Marketing (₹)'],
              ['selling_price_inr', 'Selling Price (₹)'],
              ['first_batch_units', 'First Batch Units'],
              ['safety_buffer_pct', 'Safety Buffer (%)'],
              ['monthly_sales_estimate', 'Est. Monthly Units'],
            ].map(([k, lbl]) => (
              <div key={k}>
                <label className="block text-[11px] text-soft-ink mb-1">{lbl}</label>
                <input
                  type="number"
                  value={finForm[k]}
                  onChange={(e) => setFinForm({ ...finForm, [k]: e.target.value })}
                  className="w-full rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
                />
              </div>
            ))}
          </div>

          <Button type="submit">Save Financial Plan</Button>
        </form>

        {savedPlan && (
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 pt-2">
            <div className="rounded-2xl border border-hairline bg-sand p-3">
              <p className="text-[11px] nav-caps text-soft-ink">Unit Cost</p>
              <p className="font-serif text-2xl">₹{savedPlan.unit_cost_inr}</p>
            </div>
            <div className="rounded-2xl border border-hairline bg-sand p-3">
              <p className="text-[11px] nav-caps text-soft-ink">Unit Margin</p>
              <p className="font-serif text-2xl text-good">₹{savedPlan.unit_margin_inr}</p>
            </div>
            <div className="rounded-2xl border border-hairline bg-sand p-3">
              <p className="text-[11px] nav-caps text-soft-ink">Break-even</p>
              <p className="font-serif text-2xl">{savedPlan.break_even_units ?? 'N/A'} units</p>
            </div>
            <div className="rounded-2xl border border-hairline bg-sand p-3">
              <p className="text-[11px] nav-caps text-soft-ink">Total Needed</p>
              <p className="font-serif text-2xl text-clay">
                ₹{Math.round(savedPlan.total_needed_inr).toLocaleString('en-IN')}
              </p>
            </div>
            <div className="rounded-2xl border border-hairline bg-sand p-3">
              <p className="text-[11px] nav-caps text-soft-ink">Payback</p>
              <p className="font-serif text-2xl">{savedPlan.payback_months ?? 'N/A'} mo</p>
            </div>
          </div>
        )}

        {finQ.data?.benchmarks?.length > 0 && (
          <div className="pt-2">
            <p className="text-xs nav-caps text-soft-ink mb-2">
              Category cost benchmarks (Sample estimate, replace with real quotes)
            </p>
            <div className="flex flex-wrap gap-2">
              {finQ.data.benchmarks.map((b) => (
                <Badge key={b.id}>
                  {b.item_name}: ₹{b.low_inr}–₹{b.high_inr} ({b.unit_label})
                </Badge>
              ))}
            </div>
          </div>
        )}
      </Card>

      {/* Risk Simulator */}
      <Card className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-serif text-3xl flex items-center gap-2">
              <Sliders className="h-6 w-6 text-clay" /> Risk Simulator (5,000 Monte Carlo runs)
            </h2>
            <p className="text-xs text-soft-ink">
              Estimate using Beta(k+1, n-k+1) × Triangular(low, mode, high). Edit assumptions below.
            </p>
          </div>
          <Button variant="clay" disabled={simRunning} onClick={runSimulation}>
            <TrendingUp className="h-4 w-4" />
            {simRunning ? 'Simulating...' : 'Run 5,000-run simulation'}
          </Button>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
          <div>
            <label className="block text-[11px] text-soft-ink mb-1">Launch Reach (buyers)</label>
            <input
              type="number"
              value={finForm.reach_estimate}
              onChange={(e) => setFinForm({ ...finForm, reach_estimate: e.target.value })}
              className="w-full rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-[11px] text-soft-ink mb-1">Max Loss Threshold (₹)</label>
            <input
              type="number"
              value={simForm.loss_threshold_inr}
              onChange={(e) => setSimForm({ ...simForm, loss_threshold_inr: e.target.value })}
              className="w-full rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-[11px] text-soft-ink mb-1">Pledge→Buy Low</label>
            <input
              type="number"
              step="0.05"
              value={simForm.tri_low}
              onChange={(e) => setSimForm({ ...simForm, tri_low: e.target.value })}
              className="w-full rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-[11px] text-soft-ink mb-1">Pledge→Buy Mode</label>
            <input
              type="number"
              step="0.05"
              value={simForm.tri_mode}
              onChange={(e) => setSimForm({ ...simForm, tri_mode: e.target.value })}
              className="w-full rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-[11px] text-soft-ink mb-1">Pledge→Buy High</label>
            <input
              type="number"
              step="0.05"
              value={simForm.tri_high}
              onChange={(e) => setSimForm({ ...simForm, tri_high: e.target.value })}
              className="w-full rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
            />
          </div>
        </div>

        {simResult && (
          <div className="space-y-4">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="rounded-2xl border border-hairline bg-sand p-3">
                <p className="text-[11px] nav-caps text-soft-ink">Chance of Profit</p>
                <p className="font-serif text-3xl text-good">{simResult.chance_of_profit_pct}%</p>
              </div>
              <div className="rounded-2xl border border-hairline bg-sand p-3">
                <p className="text-[11px] nav-caps text-soft-ink">Expected Profit</p>
                <p className="font-serif text-3xl">
                  ₹{Math.round(simResult.expected_profit_inr).toLocaleString('en-IN')}
                </p>
              </div>
              <div className="rounded-2xl border border-hairline bg-sand p-3">
                <p className="text-[11px] nav-caps text-soft-ink">Safe First Batch</p>
                <p className="font-serif text-3xl text-clay">{simResult.safe_batch_units} units</p>
                <p className="text-[10px] text-soft-ink">
                  ≤ {simResult.max_loss_prob_pct}% loss risk
                </p>
              </div>
              <div className="rounded-2xl border border-hairline bg-sand p-3">
                <p className="text-[11px] nav-caps text-soft-ink">P10 / P50 / P90</p>
                <p className="text-xs font-medium mt-1">
                  ₹{Math.round(simResult.p10_inr).toLocaleString('en-IN')} / ₹
                  {Math.round(simResult.p50_inr).toLocaleString('en-IN')} / ₹
                  {Math.round(simResult.p90_inr).toLocaleString('en-IN')}
                </p>
              </div>
            </div>
            <div className="h-52">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={simResult.histogram}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis
                    dataKey="bin_label"
                    tick={{ fill: 'var(--text-muted)', fontSize: 10 }}
                    stroke="var(--border)"
                  />
                  <YAxis
                    tick={{ fill: 'var(--text-muted)', fontSize: 11 }}
                    stroke="var(--border)"
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: 'var(--surface)',
                      borderColor: 'var(--border)',
                      color: 'var(--text)',
                      borderRadius: '12px',
                    }}
                    itemStyle={{ color: 'var(--text)' }}
                    labelStyle={{ color: 'var(--text-muted)' }}
                  />
                  <Bar
                    dataKey="runs"
                    name="Simulation Runs"
                    fill="var(--accent)"
                    radius={[6, 6, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <p className="text-xs text-soft-ink">{simResult.disclaimer}</p>
          </div>
        )}
      </Card>
    </div>
  );
}
