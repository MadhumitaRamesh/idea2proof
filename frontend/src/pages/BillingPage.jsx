import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, Download, ShieldCheck } from 'lucide-react';
import { apiClient, extractErrorMessage } from '../api/client';
import { useToast } from '../context/ToastContext';
import { Badge, Button, Card, ErrorState, SandboxBadge, SkeletonCard } from '../components/ui';

export default function BillingPage() {
  const { notify } = useToast();
  const qc = useQueryClient();
  const [payingPlanId, setPayingPlanId] = useState(null);

  const plansQ = useQuery({
    queryKey: ['plans'],
    queryFn: async () => (await apiClient.get('/plans')).data.items,
  });
  const subQ = useQuery({
    queryKey: ['my-subscription'],
    queryFn: async () => (await apiClient.get('/payments/subscription')).data,
  });
  const historyQ = useQuery({
    queryKey: ['payment-history'],
    queryFn: async () => (await apiClient.get('/payments/history')).data.items,
  });

  const startMockCheckout = async (plan) => {
    setPayingPlanId(plan.id);
    try {
      const orderRes = await apiClient.post('/payments/checkout', {
        plan_id: plan.id,
        idempotency_key: `ui-${plan.code}-${Date.now()}`,
      });
      const order = orderRes.data;
      const verifyRes = await apiClient.post('/payments/verify', {
        payment_id: order.payment_id,
        provider_order_id: order.provider_order_id,
        provider_payment_id: `pay_mock_${Date.now()}`,
        provider_signature: 'mock_sandbox_signature',
      });
      notify(
        `${plan.name} plan activated! Invoice ${verifyRes.data.invoice_number} generated.`,
        'good'
      );
      qc.invalidateQueries({ queryKey: ['my-subscription'] });
      qc.invalidateQueries({ queryKey: ['payment-history'] });
      qc.invalidateQueries({ queryKey: ['founder-gates'] });
    } catch (err) {
      notify(extractErrorMessage(err, 'Payment failed.'), 'bad');
    } finally {
      setPayingPlanId(null);
    }
  };

  const downloadInvoice = async (invoiceId, invoiceNumber) => {
    try {
      const res = await apiClient.get(`/payments/invoices/${invoiceId}/pdf`, {
        responseType: 'blob',
      });
      const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }));
      const a = document.createElement('a');
      a.href = url;
      a.download = `${invoiceNumber}.pdf`;
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      notify(extractErrorMessage(err, 'Could not download invoice.'), 'bad');
    }
  };

  if (plansQ.isLoading || subQ.isLoading) {
    return (
      <div className="space-y-4">
        <SkeletonCard lines={3} />
        <SkeletonCard lines={4} />
      </div>
    );
  }

  if (plansQ.isError || subQ.isError) {
    return <ErrorState onRetry={() => plansQ.refetch()} />;
  }

  const sub = subQ.data;

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <p className="nav-caps text-soft-ink">Founder Billing</p>
            <SandboxBadge label={`${sub.payment_mode} test mode`} />
          </div>
          <h1 className="font-serif text-4xl mt-1">Plans & invoices</h1>
          <p className="text-sm text-soft-ink mt-1">
            Active subscription is required to publish an idea. Test mode charges no real money.
          </p>
        </div>
        <Badge tone={sub.has_active_subscription ? 'good' : 'warning'}>
          {sub.has_active_subscription
            ? `Active · ${sub.subscription.plan.name} until ${new Date(
                sub.subscription.ends_at
              ).toLocaleDateString('en-IN')}`
            : 'No active plan'}
        </Badge>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {(plansQ.data || []).map((plan) => (
          <Card
            key={plan.id}
            className={`flex flex-col justify-between space-y-6 ${
              plan.code === 'pro' ? 'border-clay/60' : ''
            }`}
          >
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="font-serif text-3xl">{plan.name}</h2>
                {plan.code === 'pro' && <Badge tone="clay">Recommended</Badge>}
              </div>
              <p className="text-sm text-soft-ink">{plan.description}</p>
              <div className="flex items-baseline gap-1">
                <span className="font-serif text-5xl">₹{plan.price_inr}</span>
                <span className="text-xs text-soft-ink">/ {plan.billing_days} days</span>
              </div>
              <ul className="space-y-2 text-sm">
                <li className="flex items-center gap-2">
                  <Check className="h-4 w-4 text-good" />
                  Up to {plan.max_active_ideas} active idea(s) & {plan.max_variants} variants
                </li>
                {Object.entries(plan.features || {})
                  .filter(([, enabled]) => enabled)
                  .map(([feat]) => (
                    <li key={feat} className="flex items-center gap-2 capitalize">
                      <Check className="h-4 w-4 text-good" />
                      {feat.replace(/_/g, ' ')}
                    </li>
                  ))}
              </ul>
            </div>

            <Button
              variant={plan.code === 'pro' ? 'clay' : 'primary'}
              disabled={payingPlanId === plan.id}
              onClick={() => startMockCheckout(plan)}
              className="w-full"
            >
              <ShieldCheck className="h-4 w-4" />
              {payingPlanId === plan.id
                ? 'Processing test payment...'
                : `Pay ₹${plan.price_inr} (${sub.payment_mode})`}
            </Button>
          </Card>
        ))}
      </div>

      <Card className="space-y-4">
        <h2 className="font-serif text-2xl">Payment & invoice history</h2>
        {!historyQ.data?.length ? (
          <p className="text-sm text-soft-ink">No payments recorded yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="border-b border-hairline text-xs nav-caps text-soft-ink">
                <tr>
                  <th className="py-2 pr-4">Date</th>
                  <th className="py-2 pr-4">Plan</th>
                  <th className="py-2 pr-4">Amount</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2 text-right">Invoice</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-hairline">
                {historyQ.data.map((p) => (
                  <tr key={p.id}>
                    <td className="py-3 pr-4">
                      {new Date(p.created_at).toLocaleDateString('en-IN')}
                    </td>
                    <td className="py-3 pr-4 font-medium">{p.plan_name}</td>
                    <td className="py-3 pr-4">₹{p.amount_inr}</td>
                    <td className="py-3 pr-4">
                      <Badge
                        tone={
                          p.status === 'paid' ? 'good' : p.status === 'refunded' ? 'warning' : 'bad'
                        }
                      >
                        {p.status}
                      </Badge>
                    </td>
                    <td className="py-3 text-right">
                      {p.invoice_id ? (
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => downloadInvoice(p.invoice_id, p.invoice_number)}
                        >
                          <Download className="h-3.5 w-3.5" />
                          {p.invoice_number}
                        </Button>
                      ) : (
                        '—'
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
