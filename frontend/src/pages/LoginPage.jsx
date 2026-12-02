import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Link, useNavigate } from 'react-router-dom';
import { apiClient, extractErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { ThemeSwitcher } from '../context/ThemeContext';
import { useToast } from '../context/ToastContext';
import { Button, Card, FieldError } from '../components/ui';

const schema = z.object({
  email: z.string().email('Enter a valid email address'),
  password: z.string().min(1, 'Password is required'),
});

export default function LoginPage() {
  const navigate = useNavigate();
  const { setSession } = useAuth();
  const { notify } = useToast();

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm({ resolver: zodResolver(schema) });

  const onSubmit = async (values) => {
    try {
      const res = await apiClient.post('/auth/login', values);
      setSession(res.data.access_token, res.data.user);
      notify(`Welcome back, ${res.data.user.full_name}`, 'good');
      const u = res.data.user;
      if (!u.is_verified) {
        navigate('/verify-otp');
      } else if (u.role === 'founder') {
        navigate('/founder');
      } else if (u.role === 'partner') {
        navigate('/partner');
      } else if (['super_admin', 'verifier', 'moderator'].includes(u.role)) {
        navigate('/admin');
      } else {
        navigate('/explore');
      }
    } catch (err) {
      notify(extractErrorMessage(err, 'Unable to sign in.'), 'bad');
    }
  };

  return (
    <div className="min-h-screen bg-sand flex items-center justify-center px-4 py-12 grain-overlay">
      <div className="fixed top-4 right-4 z-30">
        <ThemeSwitcher compact />
      </div>
      <div className="w-full max-w-md space-y-6">
        <div className="text-center space-y-2">
          <Link to="/" className="font-serif text-3xl">
            Idea2<span className="italic text-clay">Proof</span>
          </Link>
          <h1 className="font-serif text-4xl">Sign in</h1>
          <p className="text-sm text-soft-ink">Continue validating or backing Indian products.</p>
        </div>

        <Card>
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
            <div>
              <label htmlFor="login-email" className="block text-xs nav-caps text-soft-ink mb-1.5">
                Email
              </label>
              <input
                id="login-email"
                type="email"
                autoComplete="email"
                aria-invalid={!!errors.email}
                aria-describedby={errors.email ? 'login-email-err' : undefined}
                {...register('email')}
                className="w-full rounded-xl border border-hairline bg-sand px-4 py-2.5 text-sm text-ink"
                placeholder="you@example.com"
              />
              <FieldError id="login-email-err" message={errors.email?.message} />
            </div>

            <div>
              <label
                htmlFor="login-password"
                className="block text-xs nav-caps text-soft-ink mb-1.5"
              >
                Password
              </label>
              <input
                id="login-password"
                type="password"
                autoComplete="current-password"
                aria-invalid={!!errors.password}
                aria-describedby={errors.password ? 'login-password-err' : undefined}
                {...register('password')}
                className="w-full rounded-xl border border-hairline bg-sand px-4 py-2.5 text-sm text-ink"
              />
              <FieldError id="login-password-err" message={errors.password?.message} />
            </div>

            <div className="flex justify-end">
              <Link to="/forgot-password" className="text-xs text-clay hover:underline">
                Forgot password?
              </Link>
            </div>

            <Button type="submit" disabled={isSubmitting} className="w-full">
              {isSubmitting ? 'Signing in...' : 'Sign in'}
            </Button>
          </form>
        </Card>

        <p className="text-center text-sm text-soft-ink">
          New to Idea2Proof?{' '}
          <Link to="/signup" className="text-clay font-medium hover:underline">
            Create an account
          </Link>
        </p>
        <p className="text-center text-xs text-soft-ink">
          Administrator?{' '}
          <Link to="/admin/login" className="text-clay hover:underline">
            Sign in at /admin/login
          </Link>
        </p>
      </div>
    </div>
  );
}
