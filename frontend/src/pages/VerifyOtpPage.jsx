import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { CheckCircle2 } from 'lucide-react';
import { apiClient, extractErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { Button, Card, SandboxBadge } from '../components/ui';

export default function VerifyOtpPage() {
  const { user, setUser } = useAuth();
  const { notify } = useToast();
  const navigate = useNavigate();

  const [emailCode, setEmailCode] = useState('');
  const [phoneCode, setPhoneCode] = useState('');
  const [busy, setBusy] = useState('');
  const [devHints, setDevHints] = useState(() => {
    try {
      return JSON.parse(sessionStorage.getItem('i2p_pending_otp') || '{}');
    } catch {
      return {};
    }
  });

  if (!user) return null;

  const verifyChannel = async (channel) => {
    const code = channel === 'email' ? emailCode : phoneCode;
    if (code.trim().length !== 6) {
      notify('Enter the 6-digit OTP code.', 'warning');
      return;
    }
    setBusy(`verify-${channel}`);
    try {
      const res = await apiClient.post('/otp/verify', {
        channel,
        target: channel === 'email' ? user.email : user.phone,
        purpose: channel === 'email' ? 'verify_email' : 'verify_phone',
        code: code.trim(),
      });
      if (res.data.user) {
        setUser(res.data.user);
        notify(`${channel === 'email' ? 'Email' : 'Phone'} verified!`, 'good');
        if (res.data.user.is_verified) {
          sessionStorage.removeItem('i2p_pending_otp');
          navigate(
            res.data.user.role === 'founder'
              ? '/founder'
              : res.data.user.role === 'partner'
                ? '/partner'
                : '/explore'
          );
        }
      }
    } catch (err) {
      notify(extractErrorMessage(err, 'Verification failed.'), 'bad');
    } finally {
      setBusy('');
    }
  };

  const resendChannel = async (channel) => {
    setBusy(`send-${channel}`);
    try {
      const res = await apiClient.post('/otp/send', {
        channel,
        target: channel === 'email' ? user.email : user.phone,
        purpose: channel === 'email' ? 'verify_email' : 'verify_phone',
      });
      setDevHints((prev) => ({ ...prev, [channel]: res.data }));
      notify(`New ${channel} OTP sent.`, 'info');
    } catch (err) {
      notify(extractErrorMessage(err, 'Could not resend OTP.'), 'bad');
    } finally {
      setBusy('');
    }
  };

  return (
    <div className="min-h-screen bg-sand flex items-center justify-center px-4 py-12">
      <div className="w-full max-w-lg space-y-6">
        <div className="text-center space-y-2">
          <div className="flex justify-center">
            <SandboxBadge label="Sandbox OTP mode" />
          </div>
          <h1 className="font-serif text-4xl">Verify your identity</h1>
          <p className="text-sm text-soft-ink">
            Both email and phone OTP are required before you can use Idea2Proof.
          </p>
        </div>

        <Card className="space-y-6">
          {/* Email OTP */}
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <label htmlFor="otp-email" className="text-xs nav-caps text-soft-ink">
                Email OTP · {user.email}
              </label>
              {user.email_verified && (
                <span className="inline-flex items-center gap-1 text-xs text-good font-medium">
                  <CheckCircle2 className="h-4 w-4" /> Verified
                </span>
              )}
            </div>
            {!user.email_verified && (
              <>
                {devHints?.email?.dev_otp && (
                  <p className="text-xs text-warning bg-warning/10 rounded-xl px-3 py-1.5">
                    Sandbox email OTP: <strong>{devHints.email.dev_otp}</strong>
                  </p>
                )}
                <div className="flex gap-2">
                  <input
                    id="otp-email"
                    maxLength={6}
                    value={emailCode}
                    onChange={(e) => setEmailCode(e.target.value)}
                    placeholder="6-digit code"
                    className="flex-1 rounded-xl border border-hairline bg-sand px-4 py-2 text-sm tracking-widest"
                  />
                  <Button
                    size="sm"
                    disabled={busy === 'verify-email'}
                    onClick={() => verifyChannel('email')}
                  >
                    Verify
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={busy === 'send-email'}
                    onClick={() => resendChannel('email')}
                  >
                    Resend
                  </Button>
                </div>
              </>
            )}
          </div>

          <hr className="border-hairline" />

          {/* Phone OTP */}
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <label htmlFor="otp-phone" className="text-xs nav-caps text-soft-ink">
                Phone OTP · {user.phone}
              </label>
              {user.phone_verified && (
                <span className="inline-flex items-center gap-1 text-xs text-good font-medium">
                  <CheckCircle2 className="h-4 w-4" /> Verified
                </span>
              )}
            </div>
            {!user.phone_verified && (
              <>
                {devHints?.phone?.dev_otp && (
                  <p className="text-xs text-warning bg-warning/10 rounded-xl px-3 py-1.5">
                    Sandbox SMS OTP: <strong>{devHints.phone.dev_otp}</strong>
                  </p>
                )}
                <div className="flex gap-2">
                  <input
                    id="otp-phone"
                    maxLength={6}
                    value={phoneCode}
                    onChange={(e) => setPhoneCode(e.target.value)}
                    placeholder="6-digit code"
                    className="flex-1 rounded-xl border border-hairline bg-sand px-4 py-2 text-sm tracking-widest"
                  />
                  <Button
                    size="sm"
                    disabled={busy === 'verify-phone'}
                    onClick={() => verifyChannel('phone')}
                  >
                    Verify
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={busy === 'send-phone'}
                    onClick={() => resendChannel('phone')}
                  >
                    Resend
                  </Button>
                </div>
              </>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}
