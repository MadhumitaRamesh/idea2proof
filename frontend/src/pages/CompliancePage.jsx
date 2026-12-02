import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useParams } from 'react-router-dom';
import { CheckSquare, Download, ExternalLink, Landmark, Square, Upload } from 'lucide-react';
import { apiClient, extractErrorMessage } from '../api/client';
import { useToast } from '../context/ToastContext';
import { Badge, Button, Card, ErrorState, SkeletonCard } from '../components/ui';

export default function CompliancePage() {
  const { id } = useParams();
  const { notify } = useToast();
  const qc = useQueryClient();

  const checklistQ = useQuery({
    queryKey: ['compliance-checklist', id],
    queryFn: async () => (await apiClient.get(`/compliance/ideas/${id}`)).data,
  });

  const toggleRule = async (rule) => {
    try {
      await apiClient.put(`/compliance/ideas/${id}/rules/${rule.id}`, {
        is_checked: !rule.is_checked,
        notes: rule.notes || '',
      });
      qc.invalidateQueries({ queryKey: ['compliance-checklist', id] });
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  const uploadDoc = async (rule, file) => {
    if (!file) return;
    const fd = new FormData();
    fd.append('doc_type', rule.licence_name);
    fd.append('rule_id', String(rule.id));
    fd.append('file', file);
    try {
      await apiClient.post(`/documents/ideas/${id}`, fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      notify(`Uploaded ${rule.licence_name} for verifier review.`, 'good');
      qc.invalidateQueries({ queryKey: ['compliance-checklist', id] });
      qc.invalidateQueries({ queryKey: ['founder-gates'] });
    } catch (err) {
      notify(extractErrorMessage(err, 'Document upload failed.'), 'bad');
    }
  };

  const downloadDoc = async (doc) => {
    try {
      const res = await apiClient.get(`/documents/${doc.id}/download`, { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data], { type: doc.mime_type }));
      const a = document.createElement('a');
      a.href = url;
      a.download = doc.original_name;
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  if (checklistQ.isLoading) return <SkeletonCard lines={5} />;
  if (checklistQ.isError) {
    return (
      <ErrorState message={extractErrorMessage(checklistQ.error)} onRetry={checklistQ.refetch} />
    );
  }

  const data = checklistQ.data;

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="nav-caps text-soft-ink">Compliance & Documents</p>
          <h1 className="font-serif text-4xl mt-1">{data.idea_title}</h1>
          <p className="text-sm text-soft-ink mt-1">
            Official Indian licences for your category. Documents are stored privately and reviewed
            by a Verifier.
          </p>
        </div>
        <Link to={`/founder/ideas/${id}/funding`}>
          <Button variant="clay" size="sm">
            <Landmark className="h-4 w-4" /> Next: Funds & Funding Hub
          </Button>
        </Link>
      </div>

      <div className="space-y-4">
        {(data.items || []).map((rule) => (
          <Card key={rule.id} className="space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="flex items-start gap-3">
                <button
                  type="button"
                  onClick={() => toggleRule(rule)}
                  aria-label={`Mark ${rule.licence_name} complete`}
                  className="mt-1 text-clay"
                >
                  {rule.is_checked ? (
                    <CheckSquare className="h-5 w-5" />
                  ) : (
                    <Square className="h-5 w-5" />
                  )}
                </button>
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="font-serif text-2xl">{rule.licence_name}</h2>
                    {rule.is_mandatory && <Badge tone="clay">Mandatory</Badge>}
                    {!rule.is_verified && <Badge tone="warning">Verify on the official site</Badge>}
                  </div>
                  <p className="text-sm text-soft-ink">{rule.why_needed}</p>
                  <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-soft-ink pt-1">
                    <span>
                      <strong>Where:</strong> {rule.where_to_apply}
                    </span>
                    <span>
                      <strong>Cost:</strong> {rule.typical_cost}
                    </span>
                    <span>
                      <strong>Time:</strong> {rule.typical_time}
                    </span>
                    <span>
                      <strong>Renewal:</strong> {rule.renewal_cycle}
                    </span>
                    {rule.last_verified_date && (
                      <span>
                        <strong>Verified:</strong> {rule.last_verified_date}
                      </span>
                    )}
                  </div>
                </div>
              </div>

              <div className="flex flex-wrap gap-2">
                <a
                  href={rule.official_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-full border border-hairline bg-sand px-3.5 py-1.5 text-xs hover:border-ink/40"
                >
                  Official portal <ExternalLink className="h-3.5 w-3.5" />
                </a>
                <label className="inline-flex items-center gap-1.5 cursor-pointer rounded-full bg-ink text-sand px-3.5 py-1.5 text-xs hover:opacity-90">
                  <Upload className="h-3.5 w-3.5" /> Upload PDF/Image
                  <input
                    type="file"
                    accept="application/pdf,image/jpeg,image/png"
                    onChange={(e) => uploadDoc(rule, e.target.files?.[0])}
                    className="sr-only"
                  />
                </label>
              </div>
            </div>

            {rule.documents?.length > 0 && (
              <div className="pl-8 space-y-2">
                {rule.documents.map((doc) => (
                  <div
                    key={doc.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-hairline bg-sand px-3 py-2 text-xs"
                  >
                    <div>
                      <span className="font-medium">{doc.original_name}</span>
                      {doc.reviewer_note && (
                        <p className="text-soft-ink mt-0.5">Reviewer: {doc.reviewer_note}</p>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge
                        tone={
                          doc.status === 'approved'
                            ? 'good'
                            : doc.status === 'pending'
                              ? 'warning'
                              : 'bad'
                        }
                      >
                        {doc.status.replace('_', ' ')}
                      </Badge>
                      <button
                        type="button"
                        onClick={() => downloadDoc(doc)}
                        aria-label="Download uploaded document"
                        className="text-soft-ink hover:text-ink"
                      >
                        <Download className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>
        ))}
      </div>
    </div>
  );
}
