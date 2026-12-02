import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { apiClient, extractErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { Badge, Button, Card, SandboxBadge } from '../components/ui';

export default function SettingsPage() {
  const { user, setUser } = useAuth();
  const { notify } = useToast();
  const qc = useQueryClient();

  const [profileForm, setProfileForm] = useState({
    full_name: user?.full_name || '',
    city: user?.city || '',
    state: user?.state || '',
    gender: user?.gender || '',
    bio: user?.bio || '',
  });
  const [notifForm, setNotifForm] = useState({
    notification_daily_cap: user?.notification_daily_cap || 15,
    email_notifications: user?.email_notifications ?? true,
    in_app_notifications: user?.in_app_notifications ?? true,
  });
  const [privacyPublic, setPrivacyPublic] = useState(user?.privacy_public_profile ?? false);
  const [pwForm, setPwForm] = useState({ current_password: '', new_password: '' });

  // Founder PAN & GSTIN
  const [panForm, setPanForm] = useState({ pan: '', name_on_pan: user?.full_name || '' });
  const [gstin, setGstin] = useState('');
  const [panFile, setPanFile] = useState(null);

  const { data: founderData } = useQuery({
    queryKey: ['founder-profile'],
    queryFn: async () => (await apiClient.get('/founders/profile')).data.profile,
    enabled: user?.role === 'founder' && user?.is_verified,
  });

  const saveProfile = async (e) => {
    e.preventDefault();
    try {
      const res = await apiClient.patch('/users/me/profile', profileForm);
      setUser(res.data.user);
      notify('Profile updated.', 'good');
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  const saveNotifs = async (e) => {
    e.preventDefault();
    try {
      const res = await apiClient.patch('/users/me/notifications-settings', {
        ...notifForm,
        notification_daily_cap: Number(notifForm.notification_daily_cap),
      });
      setUser(res.data.user);
      notify('Notification settings saved.', 'good');
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  const savePrivacy = async () => {
    try {
      const res = await apiClient.patch('/users/me/privacy', {
        privacy_public_profile: !privacyPublic,
      });
      setPrivacyPublic(res.data.user.privacy_public_profile);
      setUser(res.data.user);
      notify('Privacy setting updated.', 'good');
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  const changePassword = async (e) => {
    e.preventDefault();
    try {
      await apiClient.post('/auth/change-password', pwForm);
      setPwForm({ current_password: '', new_password: '' });
      notify('Password changed successfully.', 'good');
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  const submitPan = async (e) => {
    e.preventDefault();
    try {
      await apiClient.post('/founders/pan', {
        pan: panForm.pan.toUpperCase(),
        name_on_pan: panForm.name_on_pan,
      });
      notify('PAN submitted for verifier review.', 'good');
      qc.invalidateQueries({ queryKey: ['founder-profile'] });
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  const uploadPanCard = async (e) => {
    e.preventDefault();
    if (!panFile) return;
    const fd = new FormData();
    fd.append('file', panFile);
    try {
      await apiClient.post('/founders/pan/card', fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      notify('PAN card uploaded for review.', 'good');
      setPanFile(null);
      qc.invalidateQueries({ queryKey: ['founder-profile'] });
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  const submitGstin = async (e) => {
    e.preventDefault();
    try {
      await apiClient.post('/founders/gstin', { gstin: gstin.toUpperCase() });
      notify('GSTIN verified and saved.', 'good');
      qc.invalidateQueries({ queryKey: ['founder-profile'] });
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    }
  };

  return (
    <div className="space-y-8">
      <div>
        <p className="nav-caps text-soft-ink">Account</p>
        <h1 className="font-serif text-4xl mt-1">Settings & identity</h1>
      </div>

      {user?.role === 'founder' && (
        <Card className="space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-serif text-2xl">Founder identity (PAN & GSTIN)</h2>
              <p className="text-xs text-soft-ink">
                No Aadhaar is collected. PAN is encrypted at rest and displayed masked.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <SandboxBadge label="Format check sandbox" />
              <Badge
                tone={
                  founderData?.verification_status === 'approved'
                    ? 'good'
                    : founderData?.verification_status === 'rejected'
                      ? 'bad'
                      : 'warning'
                }
              >
                {founderData?.verification_status || 'unsubmitted'}
              </Badge>
            </div>
          </div>

          {founderData?.pan && (
            <div className="rounded-2xl border border-hairline bg-sand p-4 text-sm flex flex-wrap justify-between gap-2">
              <div>
                <span className="text-soft-ink">Masked PAN:</span>{' '}
                <strong>{founderData.pan.pan_masked}</strong> · Holder type{' '}
                <strong>{founderData.pan.holder_type}</strong>
              </div>
              <div className="text-xs text-soft-ink">
                Name match: {founderData.pan.name_match_score}% · Admin review:{' '}
                <strong>{founderData.pan.admin_status}</strong>
              </div>
            </div>
          )}

          <form onSubmit={submitPan} className="grid grid-cols-1 sm:grid-cols-3 gap-3 items-end">
            <div>
              <label htmlFor="pan-input" className="block text-xs nav-caps text-soft-ink mb-1">
                PAN (10 chars)
              </label>
              <input
                id="pan-input"
                maxLength={10}
                value={panForm.pan}
                onChange={(e) => setPanForm({ ...panForm, pan: e.target.value.toUpperCase() })}
                placeholder="ABCPK1234F"
                className="w-full rounded-xl border border-hairline bg-sand px-3 py-2 text-sm uppercase"
              />
            </div>
            <div>
              <label htmlFor="pan-name" className="block text-xs nav-caps text-soft-ink mb-1">
                Name on PAN
              </label>
              <input
                id="pan-name"
                value={panForm.name_on_pan}
                onChange={(e) => setPanForm({ ...panForm, name_on_pan: e.target.value })}
                className="w-full rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
              />
            </div>
            <Button type="submit">Submit PAN</Button>
          </form>

          {founderData?.pan && (
            <form onSubmit={uploadPanCard} className="flex flex-wrap items-center gap-3 pt-2">
              <input
                type="file"
                accept="image/jpeg,image/png,application/pdf"
                onChange={(e) => setPanFile(e.target.files?.[0] || null)}
                className="text-xs text-soft-ink"
              />
              <Button type="submit" size="sm" variant="secondary" disabled={!panFile}>
                Upload PAN card for review
              </Button>
            </form>
          )}

          <hr className="border-hairline" />

          <form onSubmit={submitGstin} className="grid grid-cols-1 sm:grid-cols-3 gap-3 items-end">
            <div className="sm:col-span-2">
              <label htmlFor="gstin-input" className="block text-xs nav-caps text-soft-ink mb-1">
                Optional business GSTIN (15 chars, checksum verified)
              </label>
              <input
                id="gstin-input"
                maxLength={15}
                value={gstin}
                onChange={(e) => setGstin(e.target.value.toUpperCase())}
                placeholder={founderData?.gstin || '33ABCPK1234F1Z5'}
                className="w-full rounded-xl border border-hairline bg-sand px-3 py-2 text-sm uppercase"
              />
            </div>
            <Button type="submit" variant="secondary">
              Verify GSTIN
            </Button>
          </form>
        </Card>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <h2 className="font-serif text-2xl mb-4">Profile</h2>
          <form onSubmit={saveProfile} className="space-y-3">
            {['full_name', 'city', 'state', 'gender'].map((f) => (
              <div key={f}>
                <label className="block text-xs nav-caps text-soft-ink mb-1">
                  {f.replace('_', ' ')}
                </label>
                <input
                  value={profileForm[f]}
                  onChange={(e) => setProfileForm({ ...profileForm, [f]: e.target.value })}
                  className="w-full rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
                />
              </div>
            ))}
            <div>
              <label className="block text-xs nav-caps text-soft-ink mb-1">Short bio</label>
              <textarea
                rows={3}
                value={profileForm.bio}
                onChange={(e) => setProfileForm({ ...profileForm, bio: e.target.value })}
                className="w-full rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
              />
            </div>
            <Button type="submit">Save profile</Button>
          </form>
        </Card>

        <div className="space-y-6">
          <Card>
            <h2 className="font-serif text-2xl mb-4">Notifications & privacy</h2>
            <form onSubmit={saveNotifs} className="space-y-3">
              <div>
                <label className="block text-xs nav-caps text-soft-ink mb-1">
                  Daily notification cap (1–100)
                </label>
                <input
                  type="number"
                  min={1}
                  max={100}
                  value={notifForm.notification_daily_cap}
                  onChange={(e) =>
                    setNotifForm({ ...notifForm, notification_daily_cap: e.target.value })
                  }
                  className="w-32 rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
                />
              </div>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={notifForm.email_notifications}
                  onChange={(e) =>
                    setNotifForm({ ...notifForm, email_notifications: e.target.checked })
                  }
                />
                Email notifications
              </label>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={notifForm.in_app_notifications}
                  onChange={(e) =>
                    setNotifForm({ ...notifForm, in_app_notifications: e.target.checked })
                  }
                />
                In-app notifications
              </label>
              <Button type="submit" size="sm">
                Save preferences
              </Button>
            </form>
            <hr className="border-hairline my-4" />
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium">Public supporter profile</p>
                <p className="text-xs text-soft-ink">Allow others to see your badges and level.</p>
              </div>
              <Button size="sm" variant="secondary" onClick={savePrivacy}>
                {privacyPublic ? 'Public' : 'Private'}
              </Button>
            </div>
          </Card>

          <Card>
            <h2 className="font-serif text-2xl mb-4">Change password</h2>
            <form onSubmit={changePassword} className="space-y-3">
              <input
                type="password"
                placeholder="Current password"
                value={pwForm.current_password}
                onChange={(e) => setPwForm({ ...pwForm, current_password: e.target.value })}
                className="w-full rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
              />
              <input
                type="password"
                placeholder="New password (min 10 chars)"
                value={pwForm.new_password}
                onChange={(e) => setPwForm({ ...pwForm, new_password: e.target.value })}
                className="w-full rounded-xl border border-hairline bg-sand px-3 py-2 text-sm"
              />
              <Button type="submit" size="sm">
                Update password
              </Button>
            </form>
          </Card>
        </div>
      </div>
    </div>
  );
}
