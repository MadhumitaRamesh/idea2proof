import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { AlertCircle, AlertTriangle, Plus, Trash2, Upload } from 'lucide-react';
import { apiClient, extractErrorMessage } from '../api/client';
import { useToast } from '../context/ToastContext';
import { Badge, Button, Card } from '../components/ui';

const AGE_BANDS = ['18-24', '25-34', '35-44', '45-54', '55+'];
const INDIAN_CITIES = [
  'Chennai',
  'Bengaluru',
  'Mumbai',
  'Delhi NCR',
  'Hyderabad',
  'Pune',
  'Kolkata',
  'Coimbatore',
  'Kochi',
  'Ahmedabad',
  'Jaipur',
];

export default function IdeaWizardPage() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const { notify } = useToast();

  const { data: categories = [] } = useQuery({
    queryKey: ['categories'],
    queryFn: async () => (await apiClient.get('/ideas/categories')).data.items,
  });

  const [step, setStep] = useState(1);
  const [createdIdea, setCreatedIdea] = useState(null);
  const [quality, setQuality] = useState(null);
  const [saving, setSaving] = useState(false);

  const [form, setForm] = useState({
    title: '',
    category_slug: 'food-and-beverage',
    problem: '',
    solution: '',
    target_age_bands: ['25-34'],
    target_cities: ['Chennai', 'Bengaluru'],
    listed_price_inr: 299,
    video_url: '',
    public_fields_json: {
      show_founder_name: true,
      show_problem_details: true,
      show_price: true,
      show_video: true,
    },
    variants: [
      {
        name: 'Classic Pack',
        description: 'Core flagship version for everyday buyers',
        price_inr: 299,
      },
      {
        name: 'Trial Mini Pack',
        description: 'Smaller entry pack for first-time buyers',
        price_inr: 179,
      },
    ],
    test_plan: {
      vote_goal: 50,
      pledge_goal: 15,
      duration_days: 14,
      reward_offer_title: '20% off launch batch',
      reward_offer_description: 'Top 10 supporters get a 20% discount code when we launch.',
      reward_offer_type: 'discount',
      reward_top_n: 10,
    },
  });

  const toggleArrayVal = (field, val) => {
    setForm((prev) => {
      const has = prev[field].includes(val);
      return {
        ...prev,
        [field]: has ? prev[field].filter((x) => x !== val) : [...prev[field], val],
      };
    });
  };

  const updateVariant = (idx, key, val) => {
    setForm((prev) => {
      const next = [...prev.variants];
      next[idx] = { ...next[idx], [key]: key === 'price_inr' ? Number(val) || '' : val };
      return { ...prev, variants: next };
    });
  };

  const addVariant = () => {
    if (form.variants.length >= 3) return;
    setForm((prev) => ({
      ...prev,
      variants: [
        ...prev.variants,
        {
          name: `Variant ${prev.variants.length + 1}`,
          description: '',
          price_inr: prev.listed_price_inr,
        },
      ],
    }));
  };

  const removeVariant = (idx) => {
    if (form.variants.length <= 1) return;
    setForm((prev) => ({
      ...prev,
      variants: prev.variants.filter((_, i) => i !== idx),
    }));
  };

  const saveDraft = async () => {
    setSaving(true);
    try {
      const payload = {
        ...form,
        listed_price_inr: Number(form.listed_price_inr),
        variants: form.variants.map((v) => ({
          ...v,
          price_inr: v.price_inr ? Number(v.price_inr) : null,
        })),
        test_plan: {
          ...form.test_plan,
          vote_goal: Number(form.test_plan.vote_goal),
          pledge_goal: Number(form.test_plan.pledge_goal),
          duration_days: Number(form.test_plan.duration_days),
          reward_top_n: Number(form.test_plan.reward_top_n),
        },
      };
      const res = createdIdea
        ? await apiClient.patch(`/ideas/${createdIdea.id}`, payload)
        : await apiClient.post('/ideas', payload);
      setCreatedIdea(res.data.idea);
      setQuality(res.data.quality);
      notify('Draft saved and quality checked.', 'good');
      qc.invalidateQueries({ queryKey: ['my-ideas'] });
      return res.data.idea;
    } catch (err) {
      notify(extractErrorMessage(err, 'Could not save draft.'), 'bad');
      return null;
    } finally {
      setSaving(false);
    }
  };

  const uploadImage = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    let idea = createdIdea;
    if (!idea) {
      idea = await saveDraft();
      if (!idea) return;
    }
    const fd = new FormData();
    fd.append('file', file);
    try {
      await apiClient.post(`/media/ideas/${idea.id}`, fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      const fresh = await apiClient.get(`/ideas/${idea.id}`);
      setCreatedIdea(fresh.data.idea);
      setQuality(fresh.data.idea.quality);
      notify('Product image uploaded.', 'good');
    } catch (err) {
      notify(extractErrorMessage(err, 'Image upload failed.'), 'bad');
    }
  };

  const submitForReview = async () => {
    let idea = createdIdea;
    if (!idea) {
      idea = await saveDraft();
      if (!idea) return;
    }
    setSaving(true);
    try {
      await apiClient.post(`/ideas/${idea.id}/submit`);
      notify('Idea submitted for moderation! SHA-256 timestamp proof recorded.', 'good');
      qc.invalidateQueries({ queryKey: ['my-ideas'] });
      qc.invalidateQueries({ queryKey: ['founder-gates'] });
      navigate('/founder');
    } catch (err) {
      notify(extractErrorMessage(err, 'Submission failed.'), 'bad');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-8 max-w-4xl">
      <div>
        <p className="nav-caps text-soft-ink">Idea Wizard · Step {step} of 3</p>
        <h1 className="font-serif text-4xl mt-1">Prepare your demand test</h1>
      </div>

      <div className="flex gap-2">
        {[1, 2, 3].map((s) => (
          <button
            key={s}
            type="button"
            onClick={() => setStep(s)}
            className={`rounded-full px-4 py-1.5 text-xs nav-caps border ${
              step === s
                ? 'bg-ink text-sand border-ink'
                : 'bg-surface text-soft-ink border-hairline'
            }`}
          >
            {s === 1 ? '1. Core Idea' : s === 2 ? '2. Variants & Media' : '3. Test Plan & Submit'}
          </button>
        ))}
      </div>

      {step === 1 && (
        <Card className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="iw-title" className="block text-xs nav-caps text-soft-ink mb-1">
                Product title
              </label>
              <input
                id="iw-title"
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
                placeholder="Cold-Brewed Filter Coffee Concentrate"
                className="w-full rounded-xl border border-hairline bg-sand px-4 py-2.5 text-sm"
              />
            </div>
            <div>
              <label htmlFor="iw-cat" className="block text-xs nav-caps text-soft-ink mb-1">
                Category
              </label>
              <select
                id="iw-cat"
                value={form.category_slug}
                onChange={(e) => setForm({ ...form, category_slug: e.target.value })}
                className="w-full rounded-xl border border-hairline bg-sand px-4 py-2.5 text-sm"
              >
                {categories.map((c) => (
                  <option key={c.slug} value={c.slug}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="iw-problem" className="block text-xs nav-caps text-soft-ink mb-1">
              Customer problem (be specific)
            </label>
            <textarea
              id="iw-problem"
              rows={3}
              value={form.problem}
              onChange={(e) => setForm({ ...form, problem: e.target.value })}
              placeholder="What frustration do your target buyers face today?"
              className="w-full rounded-xl border border-hairline bg-sand px-4 py-2.5 text-sm"
            />
          </div>

          <div>
            <label htmlFor="iw-solution" className="block text-xs nav-caps text-soft-ink mb-1">
              Your product solution
            </label>
            <textarea
              id="iw-solution"
              rows={3}
              value={form.solution}
              onChange={(e) => setForm({ ...form, solution: e.target.value })}
              placeholder="Ingredients, craft process, packaging, and what makes it practical."
              className="w-full rounded-xl border border-hairline bg-sand px-4 py-2.5 text-sm"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="iw-price" className="block text-xs nav-caps text-soft-ink mb-1">
                Target selling price (₹ INR)
              </label>
              <input
                id="iw-price"
                type="number"
                min={1}
                value={form.listed_price_inr}
                onChange={(e) => setForm({ ...form, listed_price_inr: e.target.value })}
                className="w-full rounded-xl border border-hairline bg-sand px-4 py-2.5 text-sm"
              />
            </div>
            <div>
              <label htmlFor="iw-video" className="block text-xs nav-caps text-soft-ink mb-1">
                Optional demo video URL
              </label>
              <input
                id="iw-video"
                value={form.video_url}
                onChange={(e) => setForm({ ...form, video_url: e.target.value })}
                placeholder="https://..."
                className="w-full rounded-xl border border-hairline bg-sand px-4 py-2.5 text-sm"
              />
            </div>
          </div>

          <div>
            <span className="block text-xs nav-caps text-soft-ink mb-2">Target age bands</span>
            <div className="flex flex-wrap gap-2">
              {AGE_BANDS.map((band) => (
                <button
                  key={band}
                  type="button"
                  onClick={() => toggleArrayVal('target_age_bands', band)}
                  className={`rounded-full border px-3 py-1 text-xs ${
                    form.target_age_bands.includes(band)
                      ? 'bg-ink text-sand border-ink'
                      : 'bg-sand text-ink border-hairline'
                  }`}
                >
                  {band}
                </button>
              ))}
            </div>
          </div>

          <div>
            <span className="block text-xs nav-caps text-soft-ink mb-2">Target cities</span>
            <div className="flex flex-wrap gap-2">
              {INDIAN_CITIES.map((city) => (
                <button
                  key={city}
                  type="button"
                  onClick={() => toggleArrayVal('target_cities', city)}
                  className={`rounded-full border px-3 py-1 text-xs ${
                    form.target_cities.includes(city)
                      ? 'bg-accent text-accent-contrast border-accent'
                      : 'bg-sand text-ink border-hairline'
                  }`}
                >
                  {city}
                </button>
              ))}
            </div>
          </div>

          <div className="flex justify-end">
            <Button onClick={() => setStep(2)}>Next: Variants & Media</Button>
          </div>
        </Card>
      )}

      {step === 2 && (
        <Card className="space-y-5">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="font-serif text-2xl">Product variants (1 to 3)</h2>
              <p className="text-xs text-soft-ink">
                Voters compare your variants head to head so you know which SKU to launch first.
              </p>
            </div>
            {form.variants.length < 3 && (
              <Button size="sm" variant="secondary" onClick={addVariant}>
                <Plus className="h-3.5 w-3.5" /> Add variant
              </Button>
            )}
          </div>

          <div className="space-y-3">
            {form.variants.map((v, idx) => (
              <div
                key={idx}
                className="rounded-2xl border border-hairline bg-sand p-4 grid grid-cols-1 sm:grid-cols-12 gap-3 items-start"
              >
                <div className="sm:col-span-4">
                  <label className="block text-[11px] nav-caps text-soft-ink mb-1">
                    Variant {idx + 1} name
                  </label>
                  <input
                    value={v.name}
                    onChange={(e) => updateVariant(idx, 'name', e.target.value)}
                    className="w-full rounded-xl border border-hairline bg-surface px-3 py-2 text-sm"
                  />
                </div>
                <div className="sm:col-span-5">
                  <label className="block text-[11px] nav-caps text-soft-ink mb-1">
                    Description
                  </label>
                  <input
                    value={v.description}
                    onChange={(e) => updateVariant(idx, 'description', e.target.value)}
                    className="w-full rounded-xl border border-hairline bg-surface px-3 py-2 text-sm"
                  />
                </div>
                <div className="sm:col-span-2">
                  <label className="block text-[11px] nav-caps text-soft-ink mb-1">Price (₹)</label>
                  <input
                    type="number"
                    value={v.price_inr}
                    onChange={(e) => updateVariant(idx, 'price_inr', e.target.value)}
                    className="w-full rounded-xl border border-hairline bg-surface px-3 py-2 text-sm"
                  />
                </div>
                <div className="sm:col-span-1 pt-6 flex justify-end">
                  {form.variants.length > 1 && (
                    <button
                      type="button"
                      onClick={() => removeVariant(idx)}
                      aria-label="Remove variant"
                      className="text-bad hover:opacity-75"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>

          <hr className="border-hairline" />

          <div className="space-y-3">
            <h3 className="font-serif text-xl">Product photos (up to 6 · JPG, PNG, WEBP ≤ 5 MB)</h3>
            <label className="inline-flex items-center gap-2 cursor-pointer rounded-full border border-hairline bg-sand px-4 py-2 text-xs nav-caps hover:border-ink/40">
              <Upload className="h-3.5 w-3.5" />
              Upload photo
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={uploadImage}
                className="sr-only"
              />
            </label>
            {createdIdea?.media?.length > 0 && (
              <div className="flex flex-wrap gap-3 pt-2">
                {createdIdea.media.map((m) => (
                  <Badge key={m.id}>{m.original_name}</Badge>
                ))}
              </div>
            )}
          </div>

          <div className="flex justify-between">
            <Button variant="secondary" onClick={() => setStep(1)}>
              Back
            </Button>
            <Button onClick={() => setStep(3)}>Next: Test Plan</Button>
          </div>
        </Card>
      )}

      {step === 3 && (
        <Card className="space-y-5">
          <h2 className="font-serif text-2xl">Test plan & visibility</h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs nav-caps text-soft-ink mb-1">Vote goal</label>
              <input
                type="number"
                min={10}
                value={form.test_plan.vote_goal}
                onChange={(e) =>
                  setForm({ ...form, test_plan: { ...form.test_plan, vote_goal: e.target.value } })
                }
                className="w-full rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs nav-caps text-soft-ink mb-1">Pledge goal</label>
              <input
                type="number"
                min={1}
                value={form.test_plan.pledge_goal}
                onChange={(e) =>
                  setForm({
                    ...form,
                    test_plan: { ...form.test_plan, pledge_goal: e.target.value },
                  })
                }
                className="w-full rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs nav-caps text-soft-ink mb-1">Duration</label>
              <select
                value={form.test_plan.duration_days}
                onChange={(e) =>
                  setForm({
                    ...form,
                    test_plan: { ...form.test_plan, duration_days: Number(e.target.value) },
                  })
                }
                className="w-full rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
              >
                <option value={7}>7 days</option>
                <option value={14}>14 days</option>
                <option value={30}>30 days</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs nav-caps text-soft-ink mb-1">
                Supporter reward offer
              </label>
              <input
                value={form.test_plan.reward_offer_title}
                onChange={(e) =>
                  setForm({
                    ...form,
                    test_plan: { ...form.test_plan, reward_offer_title: e.target.value },
                  })
                }
                className="w-full rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs nav-caps text-soft-ink mb-1">
                Top N supporters rewarded
              </label>
              <input
                type="number"
                min={1}
                value={form.test_plan.reward_top_n}
                onChange={(e) =>
                  setForm({
                    ...form,
                    test_plan: { ...form.test_plan, reward_top_n: e.target.value },
                  })
                }
                className="w-full rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="rounded-2xl border border-hairline bg-sand p-4 space-y-2">
            <p className="text-xs nav-caps text-soft-ink">Public visibility controls</p>
            <div className="flex flex-wrap gap-4 text-sm">
              {[
                ['show_founder_name', 'Show founder name publicly'],
                ['show_problem_details', 'Show full problem statement publicly'],
                ['show_video', 'Show video link publicly'],
              ].map(([k, lbl]) => (
                <label key={k} className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={form.public_fields_json[k]}
                    onChange={(e) =>
                      setForm({
                        ...form,
                        public_fields_json: {
                          ...form.public_fields_json,
                          [k]: e.target.checked,
                        },
                      })
                    }
                  />
                  {lbl}
                </label>
              ))}
            </div>
          </div>

          {quality && (
            <div className="space-y-2">
              {quality.hard_errors.map((e, i) => (
                <div
                  key={i}
                  className="flex items-center gap-2 rounded-xl border border-bad/40 bg-bad/10 px-3 py-2 text-xs text-bad"
                >
                  <AlertCircle className="h-4 w-4 shrink-0" />
                  <span>{e.message}</span>
                </div>
              ))}
              {quality.soft_warnings.map((w, i) => (
                <div
                  key={i}
                  className="flex items-center gap-2 rounded-xl border border-warning/40 bg-warning/10 px-3 py-2 text-xs text-warning"
                >
                  <AlertTriangle className="h-4 w-4 shrink-0" />
                  <span>{w.message}</span>
                </div>
              ))}
            </div>
          )}

          <div className="flex flex-wrap justify-between gap-3 pt-2">
            <Button variant="secondary" onClick={() => setStep(2)}>
              Back
            </Button>
            <div className="flex gap-2">
              <Button variant="secondary" disabled={saving} onClick={saveDraft}>
                {saving ? 'Checking...' : 'Save draft & check quality'}
              </Button>
              <Button variant="clay" disabled={saving} onClick={submitForReview}>
                Submit for moderation
              </Button>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}
