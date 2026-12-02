import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { CheckCircle2, Clock } from 'lucide-react';
import { apiClient, extractErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { ThemeSwitcher } from '../context/ThemeContext';
import { useToast } from '../context/ToastContext';
import { Button, Card, SandboxBadge } from '../components/ui';

function maskEmail(email = '') {
  const [local, domain] = email.split('@');
  if (!domain) return email;
  return `${local.slice(0, 2)}***@${domain}`;
}

function maskPhone(phone = '') {
  if (phone.length < 6) return phone;
  return `${phone.slice(0, 3)}*****${phone.slice(-3)}`;
}

function formatTimer(seconds) {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${mins}:${String(secs).padStart(2, '0')}`;
}

export default function VerifyOtpPage() {
  const { user, setUser } = useAuth();
  const { notify } = useToast();
  const navigate = useNavigate();

  const [emailCode, setEmailCode] = useState('');
  const [phoneCode, setPhoneCode] = useState('');
  const [busy, setBusy] = useState('');
  const [channelErrors, setChannelErrors] = useState({ email: '', phone: '' });
  const [expirySeconds, setExpirySeconds] = useState({ email: 300, phone: 300 });
  const [cooldownSeconds, setCooldownSeconds] = useState({ email: 30, phone: 30 });
  const [devHints, setDevHints] = useState(() => {
    try {
      return JSON.parse(sessionStorage.getItem('i2p_pending_otp') || '{}');
    } catch {
      return {};
    }
  });

  useEffect(() => {
    const id = setInterval(() => {
      setExpirySeconds((prev) => ({
        email: Math.max(0, prev.email - 1),
        phone: Math.max(0, prev.phone - 1),
      }));
      setCooldownSeconds((prev) => ({
        email: Math.max(0, prev.email - 1),
        phone: Math.max(0, prev.phone - 1),
      }));
    }, 1000);
    return () => clearInterval(id);
  }, []);

  if (!user) return null;

  const verifyChannel = async (channel) => {
    const code = channel === 'email' ? emailCode : phoneCode;
    if (code.trim().length !== 6) {
      setChannelErrors((prev) => ({ ...prev, [channel]: 'Enter the 6-digit OTP code.' }));
      return;
    }
    setChannelErrors((prev) => ({ ...prev, [channel]: '' }));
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
          const role = res.data.user.role;
          navigate(
            role === 'founder'
              ? '/founder'
              : role === 'partner'
                ? '/partner'
                : ['super_admin', 'verifier', 'moderator'].includes(role)
                  ? '/admin'
                  : '/explore'
          );
        }
      }
    } catch (err) {
      const msg = extractErrorMessage(err, 'Verification failed.');
      setChannelErrors((prev) => ({ ...prev, [channel]: msg }));
      notify(msg, 'bad');
    } finally {
      setBusy('');
    }
  };

  const resendChannel = async (channel) => {
    if (cooldownSeconds[channel] > 0) return;
    setChannelErrors((prev) => ({ ...prev, [channel]: '' }));
    setBusy(`send-${channel}`);
    try {
      const res = await apiClient.post('/otp/send', {
        channel,
        target: channel === 'email' ? user.email : user.phone,
        purpose: channel === 'email' ? 'verify_email' : 'verify_phone',
      });
      setDevHints((prev) => ({ ...prev, [channel]: res.data }));
      setExpirySeconds((prev) => ({ ...prev, [channel]: res.data.expires_in_seconds || 300 }));
      setCooldownSeconds((prev) => ({ ...prev, [channel]: res.data.cooldown_seconds || 30 }));
      notify(`New ${channel} OTP sent.`, 'info');
    } catch (err) {
      const msg = extractErrorMessage(err, 'Could not resend OTP.');
      setChannelErrors((prev) => ({ ...prev, [channel]: msg }));
      notify(msg, 'bad');
    } finally {
      setBusy('');
    }
  };

  const emailSandboxLabel =
    devHints?.email?.sandbox_label ||
    (devHints?.email?.sandbox ? 'Test mode: email caught locally' : null);
  const phoneSandboxLabel =
    devHints?.phone?.sandbox_label ||
    (devHints?.phone?.sandbox ? 'Test mode: SMS logged to console' : null);

  return (
    <div className="min-h-screen bg-sand flex items-center justify-center px-4 py-12">
      <div className="fixed top-4 right-4 z-30">
        <ThemeSwitcher compact />
      </div>
      <div className="w-full max-w-lg space-y-6">
        <div className="text-center space-y-2">
          <div className="flex flex-wrap justify-center gap-2">
            {emailSandboxLabel && <SandboxBadge label={emailSandboxLabel} />}
            {phoneSandboxLabel && <SandboxBadge label={phoneSandboxLabel} />}
          </div>
          <h1 className="font-serif text-4xl">Verify your identity</h1>
          <p className="text-sm text-soft-ink">
            Both email and phone OTP are required before you can use Idea2Proof. Codes expire in 5
            minutes (max 5 attempts, 30s resend cooldown).
          </p>
        </div>

        <Card className="space-y-6">
          {/* Email OTP */}
          <div className="space-y-2.5">
            <div className="flex items-center justify-between gap-2">
              <label htmlFor="otp-email" className="text-xs nav-caps text-soft-ink">
                Email OTP · {devHints?.email?.masked_target || maskEmail(user.email)}
              </label>
              {user.email_verified ? (
                <span className="inline-flex items-center gap-1 text-xs text-good font-medium">
                  <CheckCircle2 className="h-4 w-4" /> Verified
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 text-xs text-soft-ink">
                  <Clock className="h-3.5 w-3.5" />
                  {expirySeconds.email > 0 ? formatTimer(expirySeconds.email) : 'Expired'}
                </span>
              )}
            </div>
            {!user.email_verified && (
              <>
                {devHints?.email?.sandbox && (
                  <p className="text-xs text-soft-ink bg-surface border border-hairline rounded-xl px-3 py-2">
                    Test mode active: configure SMTP in <code>.env</code> to receive OTP emails in
                    your inbox, or check Mailpit / backend terminal logs.
                  </p>
                )}
                <div className="flex flex-wrap gap-2">
                  <input
                    id="otp-email"
                    inputMode="numeric"
                    maxLength={6}
                    value={emailCode}
                    onChange={(e) => setEmailCode(e.target.value.replace(/\D/g, ''))}
                    placeholder="6-digit code"
                    className="flex-1 min-w-[140px] rounded-xl border border-hairline bg-sand px-4 py-2 text-sm tracking-widest text-ink placeholder:text-soft-ink"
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
                    disabled={busy === 'send-email' || cooldownSeconds.email > 0}
                    onClick={() => resendChannel('email')}
                  >
                    {cooldownSeconds.email > 0 ? `Resend (${cooldownSeconds.email}s)` : 'Resend'}
                  </Button>
                </div>
                {channelErrors.email && (
                  <p role="alert" className="text-xs text-bad">
                    {channelErrors.email}
                  </p>
                )}
              </>
            )}
          </div>

          <hr className="border-hairline" />

          {/* Phone OTP */}
          <div className="space-y-2.5">
            <div className="flex items-center justify-between gap-2">
              <label htmlFor="otp-phone" className="text-xs nav-caps text-soft-ink">
                Phone OTP · {devHints?.phone?.masked_target || maskPhone(user.phone)}
              </label>
              {user.phone_verified ? (
                <span className="inline-flex items-center gap-1 text-xs text-good font-medium">
                  <CheckCircle2 className="h-4 w-4" /> Verified
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 text-xs text-soft-ink">
                  <Clock className="h-3.5 w-3.5" />
                  {expirySeconds.phone > 0 ? formatTimer(expirySeconds.phone) : 'Expired'}
                </span>
              )}
            </div>
            {!user.phone_verified && (
              <>
                {devHints?.phone?.sandbox && (
                  <p className="text-xs text-soft-ink bg-surface border border-hairline rounded-xl px-3 py-2">
                    Test mode active: set <code>SMS_MODE=twilio_verify</code> or <code>msg91</code>{' '}
                    in <code>.env</code> to receive real SMS on your phone, or check backend
                    terminal logs.
                  </p>
                )}
                <div className="flex flex-wrap gap-2">
                  <input
                    id="otp-phone"
                    inputMode="numeric"
                    maxLength={6}
                    value={phoneCode}
                    onChange={(e) => setPhoneCode(e.target.value.replace(/\D/g, ''))}
                    placeholder="6-digit code"
                    className="flex-1 min-w-[140px] rounded-xl border border-hairline bg-sand px-4 py-2 text-sm tracking-widest text-ink placeholder:text-soft-ink"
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
                    disabled={busy === 'send-phone' || cooldownSeconds.phone > 0}
                    onClick={() => resendChannel('phone')}
                  >
                    {cooldownSeconds.phone > 0 ? `Resend (${cooldownSeconds.phone}s)` : 'Resend'}
                  </Button>
                </div>
                {channelErrors.phone && (
                  <p role="alert" className="text-xs text-bad">
                    {channelErrors.phone}
                  </p>
                )}
              </>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}
