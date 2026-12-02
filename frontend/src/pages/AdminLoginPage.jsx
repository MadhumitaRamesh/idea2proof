import { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Clock, ShieldCheck } from 'lucide-react';
import { apiClient, extractErrorMessage } from '../api/client';
import { resolvePostLoginPath, useAuth } from '../context/AuthContext';
import { ThemeSwitcher } from '../context/ThemeContext';
import { useToast } from '../context/ToastContext';
import { Button, Card, SandboxBadge } from '../components/ui';

export default function AdminLoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { setSession } = useAuth();
  const { notify } = useToast();

  const [step, setStep] = useState(1);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [challengeToken, setChallengeToken] = useState('');
  const [otpMeta, setOtpMeta] = useState(null);
  const [otpCode, setOtpCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [cooldown, setCooldown] = useState(0);
  const [expiry, setExpiry] = useState(0);

  useEffect(() => {
    if (step !== 2) return undefined;
    const id = setInterval(() => {
      setCooldown((c) => Math.max(0, c - 1));
      setExpiry((e) => Math.max(0, e - 1));
    }, 1000);
    return () => clearInterval(id);
  }, [step]);

  const handleStep1 = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    setBusy(true);
    try {
      const res = await apiClient.post('/auth/admin/login', { email, password });
      setChallengeToken(res.data.challenge_token);
      setOtpMeta(res.data.otp);
      setCooldown(res.data.otp?.cooldown_seconds || 30);
      setExpiry(res.data.otp?.expires_in_seconds || 300);
      setStep(2);
      notify('Admin OTP sent to your email.', 'info');
    } catch (err) {
      const msg = extractErrorMessage(err, 'Unable to verify admin credentials.');
      setErrorMsg(msg);
      notify(msg, 'bad');
    } finally {
      setBusy(false);
    }
  };

  const handleStep2 = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    setBusy(true);
    try {
      const res = await apiClient.post('/auth/admin/verify-otp', {
        challenge_token: challengeToken,
        otp_code: otpCode.trim(),
      });
      setSession(res.data.access_token, res.data.user);
      notify(`Signed in as ${res.data.user.role.replace('_', ' ')}`, 'good');
      const target = resolvePostLoginPath(res.data.user, location.state?.from);
      navigate(target, { replace: true });
    } catch (err) {
      const msg = extractErrorMessage(err, 'Invalid OTP code.');
      setErrorMsg(msg);
      notify(msg, 'bad');
    } finally {
      setBusy(false);
    }
  };

  const handleResend = async () => {
    if (cooldown > 0) return;
    setErrorMsg('');
    setBusy(true);
    try {
      const res = await apiClient.post('/auth/admin/resend-otp', {
        challenge_token: challengeToken,
      });
      setOtpMeta(res.data.otp);
      setCooldown(res.data.otp?.cooldown_seconds || 30);
      setExpiry(res.data.otp?.expires_in_seconds || 300);
      notify('A new admin OTP has been sent.', 'info');
    } catch (err) {
      const msg = extractErrorMessage(err, 'Could not resend OTP.');
      setErrorMsg(msg);
      notify(msg, 'bad');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-sand text-ink flex items-center justify-center px-4 py-12 grain-overlay">
      <div className="fixed top-4 right-4 z-30">
        <ThemeSwitcher compact />
      </div>
      <div className="w-full max-w-md space-y-6">
        <div className="text-center space-y-2">
          <div className="inline-flex items-center gap-2 rounded-full border border-hairline bg-surface px-3.5 py-1 text-xs nav-caps text-clay">
            <ShieldCheck className="h-3.5 w-3.5" />
            Admin Console Access
          </div>
          <h1 className="font-serif text-4xl">Administrator sign in</h1>
          <p className="text-sm text-soft-ink">
            {step === 1
              ? 'Step 1 of 2 — Enter your administrator email and password.'
              : `Step 2 of 2 — Enter the 6-digit OTP sent to ${otpMeta?.masked_target || 'your email'}.`}
          </p>
        </div>

        <Card>
          {step === 1 ? (
            <form onSubmit={handleStep1} className="space-y-4">
              <div>
                <label htmlFor="adm-email" className="block text-xs nav-caps text-soft-ink mb-1.5">
                  Admin Email
                </label>
                <input
                  id="adm-email"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="admin@idea2proof.dev"
                  className="w-full rounded-xl border border-hairline bg-sand px-4 py-2.5 text-sm text-ink placeholder:text-soft-ink"
                />
              </div>

              <div>
                <label htmlFor="adm-pass" className="block text-xs nav-caps text-soft-ink mb-1.5">
                  Password
                </label>
                <input
                  id="adm-pass"
                  type="password"
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full rounded-xl border border-hairline bg-sand px-4 py-2.5 text-sm text-ink"
                />
              </div>

              {errorMsg && (
                <p role="alert" className="text-xs text-bad">
                  {errorMsg}
                </p>
              )}

              <Button type="submit" disabled={busy} className="w-full">
                {busy ? 'Checking credentials...' : 'Continue to Email OTP'}
              </Button>
            </form>
          ) : (
            <form onSubmit={handleStep2} className="space-y-4">
              <div className="flex items-center justify-between text-xs text-soft-ink">
                <span className="inline-flex items-center gap-1">
                  <Clock className="h-3.5 w-3.5" />
                  Expires in {Math.floor(expiry / 60)}:{String(expiry % 60).padStart(2, '0')}
                </span>
                {otpMeta?.sandbox && (
                  <SandboxBadge
                    label={otpMeta.sandbox_label || 'Test mode: email caught locally'}
                  />
                )}
              </div>

              {otpMeta?.sandbox && (
                <p className="text-xs text-soft-ink bg-surface border border-hairline rounded-xl px-3 py-2">
                  Test mode active: configure SMTP in <code>.env</code> to receive admin OTP emails
                  in your inbox, or check Mailpit / backend terminal logs.
                </p>
              )}

              <div>
                <label htmlFor="adm-otp" className="block text-xs nav-caps text-soft-ink mb-1.5">
                  6-digit Email OTP
                </label>
                <input
                  id="adm-otp"
                  inputMode="numeric"
                  maxLength={6}
                  required
                  value={otpCode}
                  onChange={(e) => setOtpCode(e.target.value.replace(/\D/g, ''))}
                  placeholder="000000"
                  className="w-full rounded-xl border border-hairline bg-sand px-4 py-2.5 text-center text-lg tracking-[0.35em] text-ink placeholder:text-soft-ink"
                />
              </div>

              {errorMsg && (
                <p role="alert" className="text-xs text-bad">
                  {errorMsg}
                </p>
              )}

              <Button type="submit" disabled={busy || otpCode.length !== 6} className="w-full">
                {busy ? 'Verifying...' : 'Verify & Open Console'}
              </Button>

              <div className="flex items-center justify-between pt-1">
                <button
                  type="button"
                  onClick={() => {
                    setStep(1);
                    setOtpCode('');
                    setErrorMsg('');
                  }}
                  className="text-xs text-soft-ink hover:text-ink"
                >
                  ← Back
                </button>
                <button
                  type="button"
                  disabled={busy || cooldown > 0}
                  onClick={handleResend}
                  className="text-xs text-clay disabled:opacity-50 hover:underline"
                >
                  {cooldown > 0 ? `Resend in ${cooldown}s` : 'Resend OTP'}
                </button>
              </div>
            </form>
          )}
        </Card>

        <p className="text-center text-xs text-soft-ink">
          Founder, voter, or partner?{' '}
          <Link to="/login" className="text-clay hover:underline">
            Use standard sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
