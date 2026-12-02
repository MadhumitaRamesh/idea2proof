import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { apiClient, extractErrorMessage } from '../api/client';
import { useToast } from '../context/ToastContext';
import { ThemeSwitcher } from '../context/ThemeContext';
import { Button, Card, PasswordStrengthMeter, SandboxBadge } from '../components/ui';

export default function ForgotPasswordPage() {
  const { notify } = useToast();
  const navigate = useNavigate();
  const [step, setStep] = useState(1);
  const [email, setEmail] = useState('');
  const [otpCode, setOtpCode] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [sandboxMode, setSandboxMode] = useState(false);
  const [busy, setBusy] = useState(false);

  const requestReset = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await apiClient.post('/auth/forgot-password', { email });
      setSandboxMode(Boolean(res.data?.sandbox));
      notify('Reset OTP sent if an account exists.', 'info');
      setStep(2);
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    } finally {
      setBusy(false);
    }
  };

  const confirmReset = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      await apiClient.post('/auth/reset-password', {
        email,
        otp_code: otpCode,
        new_password: newPassword,
      });
      notify('Password updated! Please sign in.', 'good');
      navigate('/login');
    } catch (err) {
      notify(extractErrorMessage(err), 'bad');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-sand flex items-center justify-center px-4 py-12">
      <div className="fixed top-4 right-4 z-30">
        <ThemeSwitcher compact />
      </div>
      <div className="w-full max-w-md space-y-6">
        <div className="text-center space-y-2">
          <h1 className="font-serif text-4xl">Reset password</h1>
          <p className="text-sm text-soft-ink">Verify via email OTP to choose a new password.</p>
        </div>

        <Card>
          {step === 1 ? (
            <form onSubmit={requestReset} className="space-y-4">
              <div>
                <label htmlFor="fp-email" className="block text-xs nav-caps text-soft-ink mb-1.5">
                  Account email
                </label>
                <input
                  id="fp-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full rounded-xl border border-hairline bg-sand px-4 py-2.5 text-sm"
                />
              </div>
              <Button type="submit" disabled={busy} className="w-full">
                {busy ? 'Sending...' : 'Send reset OTP'}
              </Button>
            </form>
          ) : (
            <form onSubmit={confirmReset} className="space-y-4">
              {sandboxMode && (
                <div className="flex items-center justify-between gap-2 rounded-xl border border-hairline bg-surface px-3 py-2 text-xs text-soft-ink">
                  <span>
                    Test mode: check Mailpit or backend terminal logs (or configure SMTP in{' '}
                    <code>.env</code>).
                  </span>
                  <SandboxBadge />
                </div>
              )}
              <div>
                <label htmlFor="fp-otp" className="block text-xs nav-caps text-soft-ink mb-1.5">
                  6-digit OTP
                </label>
                <input
                  id="fp-otp"
                  maxLength={6}
                  required
                  value={otpCode}
                  onChange={(e) => setOtpCode(e.target.value)}
                  className="w-full rounded-xl border border-hairline bg-sand px-4 py-2.5 text-sm"
                />
              </div>
              <div>
                <label htmlFor="fp-pass" className="block text-xs nav-caps text-soft-ink mb-1.5">
                  New password
                </label>
                <input
                  id="fp-pass"
                  type="password"
                  required
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="w-full rounded-xl border border-hairline bg-sand px-4 py-2.5 text-sm"
                />
                <PasswordStrengthMeter password={newPassword} />
              </div>
              <Button type="submit" disabled={busy} className="w-full">
                {busy ? 'Updating...' : 'Reset password'}
              </Button>
            </form>
          )}
        </Card>

        <p className="text-center text-sm">
          <Link to="/login" className="text-clay hover:underline">
            Back to sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
