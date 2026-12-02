import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, Download, FastForward, RefreshCw, ShieldAlert, Sparkles, X } from 'lucide-react';
import { apiClient, extractErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { Badge, Button, Card, ErrorState, SandboxBadge, SkeletonCard } from '../components/ui';

export default function AdminConsolePage() {
  const { user } = useAuth();
  const { notify } = useToast();
  const qc = useQueryClient();

  const isSuper = user?.role === 'super_admin';
  const isVerifier = isSuper || user?.role === 'verifier';
  const isMod = isSuper || user?.role === 'moderator';

  const [tab, setTab] = useState('analytics');
  const [notes, setNotes] = useState({});
  const [demoIdeaId, setDemoIdeaId] = useState('');

  const analyticsQ = useQuery({
    queryKey: ['admin-analytics'],
    queryFn: async () => (await apiClient.get('/admin/analytics')).data,
  });

  const foundersQ = useQuery({
    queryKey: ['admin-founders'],
    queryFn: async () => (await apiClient.get('/admin/founders?status_filter=pending')).data.items,
    enabled: isVerifier && tab === 'founders',
  });

  const modQ = useQuery({
    queryKey: ['admin-moderation'],
    queryFn: async () =>
      (await apiClient.get('/admin/moderation/ideas?state=submitted')).data.items,
    enabled: isMod && tab === 'moderation',
  });

  const docsQ = useQuery({
    queryKey: ['admin-docs'],
    queryFn: async () => (await apiClient.get('/documents/queue?doc_status=pending')).data.items,
    enabled: isVerifier && tab === 'documents',
  });

  const partnersQ = useQuery({
    queryKey: ['admin-partners'],
    queryFn: async () => (await apiClient.get('/admin/partners?status_filter=pending')).data.items,
    enabled: isSuper && tab === 'partners',
  });

  const fraudQ = useQuery({
    queryKey: ['admin-fraud'],
    queryFn: async () => (await apiClient.get('/admin/fraud?status_filter=open')).data.items,
    enabled: isMod && tab === 'fraud',
  });

  const auditQ = useQuery({
    queryKey: ['admin-audit'],
    queryFn: async () => (await apiClient.get('/admin/audit-log')).data.items,
    enabled: isSuper && tab === 'audit',
  });

  const settingsQ = useQuery({
    queryKey: ['admin-settings'],
    queryFn: async () => (await apiClient.get('/settings')).data.items,
    enabled: isSuper && tab === 'demo',
  });

  const decideFounder = async (profileId, decision) => {
    try {
      await apiClient.post(`/admin/founders/${profileId}/decision`, {
        decision,
        note: notes[`f-${profileId}`] || '',
      });
      notify(`Founder ${decision}.`, 'good');
      qc.invalidateQueries({ queryKey: ['admin-founders'] });
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  const decideIdea = async (ideaId, decision) => {
    try {
      await apiClient.post(`/admin/moderation/ideas/${ideaId}/decision`, {
        decision,
        note:
          notes[`i-${ideaId}`] || (decision === 'approve' ? 'Approved' : 'Please revise details'),
      });
      notify(`Idea ${decision}.`, 'good');
      qc.invalidateQueries({ queryKey: ['admin-moderation'] });
      qc.invalidateQueries({ queryKey: ['admin-analytics'] });
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  const decideDoc = async (docId, decision) => {
    try {
      await apiClient.post(`/documents/${docId}/review`, {
        decision,
        note:
          notes[`d-${docId}`] ||
          (decision === 'approved' ? 'Verified' : 'Please upload clearer scan'),
      });
      notify(`Document ${decision}.`, 'good');
      qc.invalidateQueries({ queryKey: ['admin-docs'] });
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  const decidePartner = async (partnerId, decision) => {
    try {
      await apiClient.post(`/admin/partners/${partnerId}/decision`, {
        decision,
        note: notes[`p-${partnerId}`] || '',
      });
      notify(`Partner ${decision}.`, 'good');
      qc.invalidateQueries({ queryKey: ['admin-partners'] });
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  const resolveFraud = async (flagId, decision, freezeUser = false) => {
    try {
      await apiClient.post(`/admin/fraud/${flagId}/resolve`, {
        decision,
        freeze_user: freezeUser,
      });
      notify(`Fraud flag ${decision}.`, 'good');
      qc.invalidateQueries({ queryKey: ['admin-fraud'] });
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  const exportAuditCsv = async () => {
    try {
      const res = await apiClient.get('/admin/audit-log/export.csv', { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data], { type: 'text/csv' }));
      const a = document.createElement('a');
      a.href = url;
      a.download = 'idea2proof_audit_log.csv';
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  const runDemoAction = async (kind) => {
    try {
      if (kind === 'reset') {
        await apiClient.post('/admin/demo/reset');
        notify('Demo data reset successfully.', 'good');
      } else if (kind === 'ff') {
        await apiClient.post(`/admin/demo/ideas/${demoIdeaId}/fast-forward`);
        notify(`Idea #${demoIdeaId} fast-forwarded to verdict_ready.`, 'good');
      } else if (kind === 'batch') {
        const res = await apiClient.post(`/admin/demo/ideas/${demoIdeaId}/synthetic-responses`, {
          count: 35,
          profile: 'go',
        });
        notify(
          `Added ${res.data.added} synthetic responses (Score: ${res.data.demand_score}).`,
          'good'
        );
      }
      qc.invalidateQueries({ queryKey: ['admin-analytics'] });
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  const tabs = [
    { key: 'analytics', label: 'Analytics', show: true },
    { key: 'founders', label: 'Founders (PAN)', show: isVerifier },
    { key: 'moderation', label: 'Idea Moderation', show: isMod },
    { key: 'documents', label: 'Documents', show: isVerifier },
    { key: 'partners', label: 'Partners', show: isSuper },
    { key: 'fraud', label: 'Fraud Flags', show: isMod },
    { key: 'audit', label: 'Audit Log', show: isSuper },
    { key: 'demo', label: 'Settings & Demo', show: isSuper },
  ].filter((t) => t.show);

  if (analyticsQ.isLoading) return <SkeletonCard lines={5} />;
  if (analyticsQ.isError) return <ErrorState onRetry={analyticsQ.refetch} />;

  const ana = analyticsQ.data;

  return (
    <div className="space-y-8">
      <div>
        <p className="nav-caps text-soft-ink">Administration · {user?.role?.replace('_', ' ')}</p>
        <h1 className="font-serif text-4xl mt-1">Admin Console</h1>
      </div>

      <div className="flex flex-wrap gap-2">
        {tabs.map((t) => (
          <button
            key={t.key}
            type="button"
            onClick={() => setTab(t.key)}
            className={`rounded-full border px-4 py-1.5 text-xs nav-caps ${
              tab === t.key
                ? 'bg-ink text-sand border-ink'
                : 'bg-surface text-soft-ink border-hairline hover:text-ink'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === 'analytics' && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            {[
              ['Total Users', ana.overview.total_users],
              ['Active Live Ideas', ana.overview.live_ideas],
              ['Total Responses', ana.overview.total_responses],
              ['Paid Revenue', `₹${(ana.overview.total_revenue_inr || 0).toLocaleString('en-IN')}`],
              ['Active Pledges', ana.overview.active_pledges],
              ['Approved Partners', ana.overview.approved_partners],
              ['Open Fraud Flags', ana.overview.open_fraud_flags],
              ['Total Ideas', ana.overview.total_ideas],
            ].map(([label, val]) => (
              <Card key={label} className="p-4">
                <p className="text-[11px] nav-caps text-soft-ink">{label}</p>
                <p className="font-serif text-3xl mt-1">{val}</p>
              </Card>
            ))}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <Card className="space-y-3">
              <h2 className="font-serif text-2xl">Verdict split</h2>
              <div className="grid grid-cols-2 gap-3">
                {Object.entries(ana.verdict_split || {}).map(([k, v]) => (
                  <div
                    key={k}
                    className="rounded-xl border border-hairline bg-sand p-3 flex justify-between text-sm"
                  >
                    <span>{k}</span>
                    <strong>{v}</strong>
                  </div>
                ))}
              </div>
            </Card>
            <Card className="space-y-3">
              <h2 className="font-serif text-2xl">6-Gate conversion funnel</h2>
              <div className="space-y-2">
                {(ana.gate_conversion || []).map((g) => (
                  <div
                    key={g.gate}
                    className="flex items-center justify-between text-sm border-b border-hairline pb-1.5"
                  >
                    <span>{g.gate}</span>
                    <strong>{g.count}</strong>
                  </div>
                ))}
              </div>
            </Card>
          </div>
        </div>
      )}

      {tab === 'founders' && (
        <Card className="space-y-4">
          <h2 className="font-serif text-2xl">Pending founder PAN verifications</h2>
          {!foundersQ.data?.length ? (
            <p className="text-sm text-soft-ink">No pending founders to verify.</p>
          ) : (
            foundersQ.data.map((f) => (
              <div
                key={f.profile_id}
                className="rounded-2xl border border-hairline bg-sand p-4 space-y-2"
              >
                <div className="flex flex-wrap justify-between gap-2">
                  <div>
                    <p className="font-semibold">{f.full_name}</p>
                    <p className="text-xs text-soft-ink">
                      {f.email} · PAN {f.pan_masked || 'N/A'} · Name match {f.name_match_score ?? 0}
                      %
                    </p>
                  </div>
                  <div className="flex gap-2">
                    <Button
                      size="sm"
                      variant="clay"
                      onClick={() => decideFounder(f.profile_id, 'approved')}
                    >
                      <Check className="h-3.5 w-3.5" /> Approve
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => decideFounder(f.profile_id, 'rejected')}
                    >
                      <X className="h-3.5 w-3.5" /> Reject
                    </Button>
                  </div>
                </div>
              </div>
            ))
          )}
        </Card>
      )}

      {tab === 'moderation' && (
        <Card className="space-y-4">
          <h2 className="font-serif text-2xl">Ideas awaiting moderation</h2>
          {!modQ.data?.length ? (
            <p className="text-sm text-soft-ink">No submitted ideas in the queue.</p>
          ) : (
            modQ.data.map((idea) => (
              <div
                key={idea.id}
                className="rounded-2xl border border-hairline bg-sand p-4 space-y-3"
              >
                <div className="flex flex-wrap justify-between gap-2">
                  <div>
                    <h3 className="font-serif text-2xl">{idea.title}</h3>
                    <p className="text-xs text-soft-ink">
                      {idea.category.name} · ₹{idea.listed_price_inr} · {idea.variants.length}{' '}
                      variants
                    </p>
                  </div>
                  <Badge>{idea.state}</Badge>
                </div>
                <p className="text-sm text-ink">{idea.solution}</p>
                {idea.copy_matches?.length > 0 && (
                  <p className="text-xs text-warning">
                    Similarity warning (pg_trgm): matches &ldquo;{idea.copy_matches[0].title}&rdquo;
                    ({Math.round(idea.copy_matches[0].similarity * 100)}%)
                  </p>
                )}
                <input
                  placeholder="Moderation note (required for reject / changes)..."
                  value={notes[`i-${idea.id}`] || ''}
                  onChange={(e) => setNotes({ ...notes, [`i-${idea.id}`]: e.target.value })}
                  className="w-full rounded-xl border border-hairline bg-surface px-3 py-2 text-sm"
                />
                <div className="flex flex-wrap gap-2">
                  <Button size="sm" variant="clay" onClick={() => decideIdea(idea.id, 'approve')}>
                    Approve & Go Live
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => decideIdea(idea.id, 'request_changes')}
                  >
                    Request changes
                  </Button>
                  <Button size="sm" variant="danger" onClick={() => decideIdea(idea.id, 'reject')}>
                    Reject
                  </Button>
                </div>
              </div>
            ))
          )}
        </Card>
      )}

      {tab === 'documents' && (
        <Card className="space-y-4">
          <h2 className="font-serif text-2xl">Pending compliance documents</h2>
          {!docsQ.data?.length ? (
            <p className="text-sm text-soft-ink">No documents awaiting review.</p>
          ) : (
            docsQ.data.map((d) => (
              <div key={d.id} className="rounded-2xl border border-hairline bg-sand p-4 space-y-2">
                <div className="flex flex-wrap justify-between gap-2">
                  <div>
                    <p className="font-semibold text-sm">{d.doc_type}</p>
                    <p className="text-xs text-soft-ink">
                      {d.idea_title} · {d.founder_name} · {d.original_name}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Button size="sm" variant="clay" onClick={() => decideDoc(d.id, 'approved')}>
                      Approve
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => decideDoc(d.id, 'reupload_requested')}
                    >
                      Request re-upload
                    </Button>
                    <Button size="sm" variant="danger" onClick={() => decideDoc(d.id, 'rejected')}>
                      Reject
                    </Button>
                  </div>
                </div>
              </div>
            ))
          )}
        </Card>
      )}

      {tab === 'partners' && (
        <Card className="space-y-4">
          <h2 className="font-serif text-2xl">Pending partner approvals</h2>
          {!partnersQ.data?.length ? (
            <p className="text-sm text-soft-ink">No pending VC or incubator applications.</p>
          ) : (
            partnersQ.data.map((p) => (
              <div
                key={p.partner_id}
                className="rounded-2xl border border-hairline bg-sand p-4 flex flex-wrap justify-between items-center gap-3"
              >
                <div>
                  <p className="font-semibold">
                    {p.org_name} ({p.partner_type.toUpperCase()})
                  </p>
                  <p className="text-xs text-soft-ink">
                    {p.contact_name} · {p.contact_email} · {p.website}
                  </p>
                </div>
                <div className="flex gap-2">
                  <Button
                    size="sm"
                    variant="clay"
                    onClick={() => decidePartner(p.partner_id, 'approved')}
                  >
                    Approve
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => decidePartner(p.partner_id, 'rejected')}
                  >
                    Reject
                  </Button>
                </div>
              </div>
            ))
          )}
        </Card>
      )}

      {tab === 'fraud' && (
        <Card className="space-y-4">
          <h2 className="font-serif text-2xl flex items-center gap-2">
            <ShieldAlert className="h-5 w-5 text-bad" /> Open fraud flags
          </h2>
          {!fraudQ.data?.length ? (
            <p className="text-sm text-soft-ink">No open fraud flags.</p>
          ) : (
            fraudQ.data.map((f) => (
              <div
                key={f.id}
                className="rounded-2xl border border-bad/30 bg-bad/5 p-4 flex flex-wrap justify-between items-center gap-3"
              >
                <div>
                  <p className="font-semibold text-sm">{f.reason_code}</p>
                  <p className="text-xs text-soft-ink">
                    User #{f.user_id} · Idea #{f.idea_id || '—'} · {f.details}
                  </p>
                </div>
                <div className="flex gap-2">
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => resolveFraud(f.id, 'cleared', false)}
                  >
                    Clear flag
                  </Button>
                  <Button
                    size="sm"
                    variant="danger"
                    onClick={() => resolveFraud(f.id, 'confirmed', true)}
                  >
                    Confirm & Freeze User
                  </Button>
                </div>
              </div>
            ))
          )}
        </Card>
      )}

      {tab === 'audit' && (
        <Card className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-serif text-2xl">Audit log</h2>
            <Button size="sm" variant="secondary" onClick={exportAuditCsv}>
              <Download className="h-4 w-4" /> Export CSV
            </Button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="border-b border-hairline nav-caps text-soft-ink">
                <tr>
                  <th className="py-2 pr-3">Time</th>
                  <th className="py-2 pr-3">Action</th>
                  <th className="py-2 pr-3">Entity</th>
                  <th className="py-2">Actor</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-hairline">
                {(auditQ.data || []).map((a) => (
                  <tr key={a.id}>
                    <td className="py-2 pr-3">{new Date(a.created_at).toLocaleString('en-IN')}</td>
                    <td className="py-2 pr-3 font-mono">{a.action}</td>
                    <td className="py-2 pr-3">
                      {a.entity_type} #{a.entity_id}
                    </td>
                    <td className="py-2">
                      {a.actor_user_id ? `User #${a.actor_user_id}` : 'DB trigger'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {tab === 'demo' && (
        <div className="space-y-6">
          <Card className="space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="font-serif text-2xl">Demo tools (non-production only)</h2>
              <SandboxBadge label="Development only" />
            </div>
            <div className="flex flex-wrap items-end gap-3">
              <div>
                <label className="block text-xs nav-caps text-soft-ink mb-1">Target Idea ID</label>
                <input
                  type="number"
                  placeholder="e.g. 2"
                  value={demoIdeaId}
                  onChange={(e) => setDemoIdeaId(e.target.value)}
                  className="w-36 rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
                />
              </div>
              <Button
                size="sm"
                variant="secondary"
                disabled={!demoIdeaId}
                onClick={() => runDemoAction('batch')}
              >
                <Sparkles className="h-4 w-4" /> Add 35 synthetic responses
              </Button>
              <Button
                size="sm"
                variant="secondary"
                disabled={!demoIdeaId}
                onClick={() => runDemoAction('ff')}
              >
                <FastForward className="h-4 w-4" /> Fast-forward voting
              </Button>
              <Button size="sm" variant="danger" onClick={() => runDemoAction('reset')}>
                <RefreshCw className="h-4 w-4" /> Reset demo data
              </Button>
            </div>
          </Card>

          <Card className="space-y-3">
            <h2 className="font-serif text-2xl">Platform settings (live from DB)</h2>
            <div className="space-y-2">
              {(settingsQ.data || []).map((s) => (
                <div key={s.key} className="rounded-xl border border-hairline bg-sand p-3 text-xs">
                  <p className="font-mono font-semibold text-clay">{s.key}</p>
                  <p className="text-soft-ink mb-1">{s.description}</p>
                  <pre className="overflow-x-auto text-[11px]">{JSON.stringify(s.value_json)}</pre>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
