import { useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { ShieldCheck } from 'lucide-react';
import { apiClient, extractErrorMessage } from '../api/client';
import { useToast } from '../context/ToastContext';
import { Button, Card, SandboxBadge } from '../components/ui';

export default function MockAaPage() {
  const [params] = useSearchParams();
  const ideaId = params.get('ideaId');
  const navigate = useNavigate();
  const { notify } = useToast();
  const [sampleBalance, setSampleBalance] = useState('125000');
  const [busy, setBusy] = useState(false);

  const approveConsent = async () => {
    if (!ideaId) {
      notify('Missing idea reference.', 'bad');
      return;
    }
    setBusy(true);
    try {
      const res = await apiClient.post(`/funds/ideas/${ideaId}/check`, {
        mode: 'aa_mock',
        available_amount_inr: Number(sampleBalance) || 125000,
      });
      notify(`Sandbox consent ${res.data.check.consent_id} approved!`, 'good');
      navigate(`/founder/ideas/${ideaId}/funding`);
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-sand flex items-center justify-center px-4 py-12">
      <Card className="max-w-md w-full space-y-5">
        <div className="flex items-center justify-between">
          <span className="font-serif text-2xl">Account Aggregator</span>
          <SandboxBadge label="Sandbox /mock-aa" />
        </div>
        <p className="text-sm text-soft-ink">
          This simulated RBI Account Aggregator consent screen returns sample computed balance data
          only. Idea2Proof never stores raw bank statements or account numbers.
        </p>
        <div>
          <label htmlFor="aa-bal" className="block text-xs nav-caps text-soft-ink mb-1">
            Simulated available balance (₹ INR)
          </label>
          <input
            id="aa-bal"
            type="number"
            min={0}
            value={sampleBalance}
            onChange={(e) => setSampleBalance(e.target.value)}
            className="w-full rounded-xl border border-hairline bg-sand px-4 py-2.5 text-sm"
          />
        </div>
        <div className="flex gap-2">
          <Button
            variant="secondary"
            className="flex-1"
            onClick={() => navigate(ideaId ? `/founder/ideas/${ideaId}/funding` : '/founder')}
          >
            Cancel
          </Button>
          <Button variant="clay" className="flex-1" disabled={busy} onClick={approveConsent}>
            <ShieldCheck className="h-4 w-4" />
            {busy ? 'Authorising...' : 'Approve consent'}
          </Button>
        </div>
      </Card>
    </div>
  );
}
