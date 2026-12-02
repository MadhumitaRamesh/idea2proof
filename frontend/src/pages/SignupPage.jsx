import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Link, useNavigate } from 'react-router-dom';
import { apiClient, extractErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { ThemeSwitcher } from '../context/ThemeContext';
import { useToast } from '../context/ToastContext';
import { Button, Card, FieldError, PasswordStrengthMeter } from '../components/ui';

const schema = z
  .object({
    full_name: z.string().min(2, 'Enter your full name'),
    email: z.string().email('Enter a valid email address'),
    phone: z.string().min(10, 'Enter a valid phone number'),
    password: z
      .string()
      .min(10, 'Password must be at least 10 characters')
      .regex(/[A-Z]/, 'Include an uppercase letter')
      .regex(/[a-z]/, 'Include a lowercase letter')
      .regex(/[0-9]/, 'Include a number'),
    role: z.enum(['founder', 'voter', 'partner']),
    city: z.string().optional(),
    state: z.string().optional(),
    org_name: z.string().optional(),
    partner_type: z.enum(['vc', 'incubator']).optional(),
    website: z.string().optional(),
  })
  .refine(
    (data) => data.role !== 'partner' || (data.org_name && data.org_name.trim().length >= 2),
    {
      message: 'Organisation name is required for partners',
      path: ['org_name'],
    }
  );

export default function SignupPage() {
  const navigate = useNavigate();
  const { setSession } = useAuth();
  const { notify } = useToast();

  const {
    register,
    handleSubmit,
    watch,
    formState: { errors, isSubmitting },
  } = useForm({
    resolver: zodResolver(schema),
    defaultValues: { role: 'founder', partner_type: 'vc' },
  });

  const role = watch('role');
  const password = watch('password', '');

  const onSubmit = async (values) => {
    try {
      const res = await apiClient.post('/auth/signup', values);
      setSession(res.data.access_token, res.data.user);
      if (res.data.otp) {
        sessionStorage.setItem('i2p_pending_otp', JSON.stringify(res.data.otp));
      }
      notify('Account created! Verify your email and phone OTP to continue.', 'good');
      navigate('/verify-otp');
    } catch (err) {
      notify(extractErrorMessage(err, 'Could not create account.'), 'bad');
    }
  };

  return (
    <div className="min-h-screen bg-sand flex items-center justify-center px-4 py-12 grain-overlay">
      <div className="fixed top-4 right-4 z-30">
        <ThemeSwitcher compact />
      </div>
      <div className="w-full max-w-lg space-y-6">
        <div className="text-center space-y-2">
          <Link to="/" className="font-serif text-3xl">
            Idea2<span className="italic text-clay">Proof</span>
          </Link>
          <h1 className="font-serif text-4xl">Create your account</h1>
          <p className="text-sm text-soft-ink">
            No Aadhaar required. Dual email & phone OTP keeps voting honest.
          </p>
        </div>

        <Card>
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
            <div>
              <span className="block text-xs nav-caps text-soft-ink mb-2">I am joining as</span>
              <div className="grid grid-cols-3 gap-2">
                {[
                  { value: 'founder', label: 'Founder' },
                  { value: 'voter', label: 'Voter (Free)' },
                  { value: 'partner', label: 'Partner (VC/Inc)' },
                ].map((opt) => (
                  <label
                    key={opt.value}
                    className={`cursor-pointer rounded-full border px-3 py-2 text-center text-xs font-medium transition-colors ${
                      role === opt.value
                        ? 'border-ink bg-ink text-sand'
                        : 'border-hairline bg-sand text-ink hover:border-ink/40'
                    }`}
                  >
                    <input
                      type="radio"
                      value={opt.value}
                      {...register('role')}
                      className="sr-only"
                    />
                    {opt.label}
                  </label>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="su-name" className="block text-xs nav-caps text-soft-ink mb-1.5">
                  Full name
                </label>
                <input
                  id="su-name"
                  {...register('full_name')}
                  className="w-full rounded-xl border border-hairline bg-sand px-4 py-2.5 text-sm"
                  placeholder="Priya Krishnan"
                />
                <FieldError message={errors.full_name?.message} />
              </div>
              <div>
                <label htmlFor="su-phone" className="block text-xs nav-caps text-soft-ink mb-1.5">
                  Phone (+91)
                </label>
                <input
                  id="su-phone"
                  {...register('phone')}
                  className="w-full rounded-xl border border-hairline bg-sand px-4 py-2.5 text-sm"
                  placeholder="+919876543210"
                />
                <FieldError message={errors.phone?.message} />
              </div>
            </div>

            <div>
              <label htmlFor="su-email" className="block text-xs nav-caps text-soft-ink mb-1.5">
                Email
              </label>
              <input
                id="su-email"
                type="email"
                {...register('email')}
                className="w-full rounded-xl border border-hairline bg-sand px-4 py-2.5 text-sm"
                placeholder="priya@brand.in"
              />
              <FieldError message={errors.email?.message} />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="su-city" className="block text-xs nav-caps text-soft-ink mb-1.5">
                  City
                </label>
                <input
                  id="su-city"
                  {...register('city')}
                  className="w-full rounded-xl border border-hairline bg-sand px-4 py-2.5 text-sm"
                  placeholder="Chennai"
                />
              </div>
              <div>
                <label htmlFor="su-state" className="block text-xs nav-caps text-soft-ink mb-1.5">
                  State
                </label>
                <input
                  id="su-state"
                  {...register('state')}
                  className="w-full rounded-xl border border-hairline bg-sand px-4 py-2.5 text-sm"
                  placeholder="Tamil Nadu"
                />
              </div>
            </div>

            {role === 'partner' && (
              <div className="rounded-2xl border border-hairline bg-sand/70 p-4 space-y-3">
                <p className="text-xs nav-caps text-clay">Partner organisation details</p>
                <div>
                  <label htmlFor="su-org" className="block text-xs text-soft-ink mb-1">
                    Organisation name
                  </label>
                  <input
                    id="su-org"
                    {...register('org_name')}
                    className="w-full rounded-xl border border-hairline bg-surface px-3 py-2 text-sm"
                    placeholder="Kaveri Seed Ventures"
                  />
                  <FieldError message={errors.org_name?.message} />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label htmlFor="su-ptype" className="block text-xs text-soft-ink mb-1">
                      Type
                    </label>
                    <select
                      id="su-ptype"
                      {...register('partner_type')}
                      className="w-full rounded-xl border border-hairline bg-surface px-3 py-2 text-sm"
                    >
                      <option value="vc">Venture Capital</option>
                      <option value="incubator">Incubator / Accelerator</option>
                    </select>
                  </div>
                  <div>
                    <label htmlFor="su-web" className="block text-xs text-soft-ink mb-1">
                      Website
                    </label>
                    <input
                      id="su-web"
                      {...register('website')}
                      className="w-full rounded-xl border border-hairline bg-surface px-3 py-2 text-sm"
                      placeholder="https://example.in"
                    />
                  </div>
                </div>
              </div>
            )}

            <div>
              <label htmlFor="su-pass" className="block text-xs nav-caps text-soft-ink mb-1.5">
                Password
              </label>
              <input
                id="su-pass"
                type="password"
                {...register('password')}
                className="w-full rounded-xl border border-hairline bg-sand px-4 py-2.5 text-sm"
              />
              <PasswordStrengthMeter password={password} />
              <FieldError message={errors.password?.message} />
            </div>

            <Button type="submit" disabled={isSubmitting} className="w-full">
              {isSubmitting ? 'Creating account...' : 'Create account'}
            </Button>
          </form>
        </Card>

        <p className="text-center text-sm text-soft-ink">
          Already have an account?{' '}
          <Link to="/login" className="text-clay font-medium hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
