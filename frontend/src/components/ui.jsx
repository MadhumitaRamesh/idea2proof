import { CheckCircle2, Circle, Clock, AlertTriangle, FlaskConical, Sparkles } from 'lucide-react';

export function Button({
  children,
  variant = 'primary',
  size = 'md',
  className = '',
  type = 'button',
  ...props
}) {
  const base =
    'inline-flex items-center justify-center gap-2 rounded-full font-medium transition-all duration-150 disabled:opacity-50 disabled:cursor-not-allowed';
  const variants = {
    primary: 'bg-ink text-sand hover:opacity-90',
    secondary: 'border border-hairline bg-surface text-ink hover:border-ink/40',
    clay: 'bg-accent text-accent-contrast hover:opacity-90',
    ghost: 'text-soft-ink hover:text-ink hover:bg-surface',
    danger: 'bg-danger text-accent-contrast hover:opacity-90',
  };
  const sizes = {
    sm: 'px-3.5 py-1.5 text-xs',
    md: 'px-5 py-2.5 text-sm',
    lg: 'px-7 py-3.5 text-sm',
  };
  return (
    <button
      type={type}
      className={`${base} ${variants[variant] || variants.primary} ${sizes[size]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}

export function Card({ children, className = '' }) {
  return (
    <div
      className={`rounded-card border border-hairline bg-surface/90 backdrop-blur-sm p-6 shadow-soft text-ink ${className}`}
    >
      {children}
    </div>
  );
}

export function Badge({ children, tone = 'neutral', className = '' }) {
  const tones = {
    neutral: 'border-hairline bg-sand text-soft-ink',
    good: 'border-good/40 bg-good/15 text-good',
    warning: 'border-warning/40 bg-warning/15 text-warning',
    bad: 'border-bad/40 bg-bad/15 text-bad',
    clay: 'border-clay/40 bg-clay/15 text-clay',
  };
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium ${
        tones[tone] || tones.neutral
      } ${className}`}
    >
      {children}
    </span>
  );
}

export function SandboxBadge({ label = 'Sandbox' }) {
  return (
    <Badge tone="warning" className="uppercase tracking-wider text-[10px]">
      <FlaskConical className="h-3 w-3" />
      {label}
    </Badge>
  );
}

export function DemoBadge() {
  return (
    <Badge tone="clay" className="uppercase tracking-wider text-[10px]">
      <Sparkles className="h-3 w-3" />
      Demo data
    </Badge>
  );
}

export function SkeletonCard({ lines = 3 }) {
  return (
    <div
      className="rounded-card border border-hairline bg-surface/70 p-6 animate-pulse space-y-3"
      aria-busy="true"
      aria-label="Loading content"
    >
      <div className="h-5 w-1/3 rounded-full bg-surface-2" />
      {Array.from({ length: lines }).map((_, i) => (
        <div key={i} className="h-3.5 w-full rounded-full bg-surface-2" />
      ))}
    </div>
  );
}

export function EmptyState({ title, description, action }) {
  return (
    <Card className="text-center py-12 space-y-4">
      <h3 className="font-serif text-2xl text-ink">{title}</h3>
      <p className="text-sm text-soft-ink max-w-md mx-auto">{description}</p>
      {action && <div className="pt-2">{action}</div>}
    </Card>
  );
}

export function ErrorState({ message = 'Unable to load this section.', onRetry }) {
  return (
    <Card className="border-bad/40 text-center py-10 space-y-3">
      <AlertTriangle className="h-7 w-7 text-bad mx-auto" />
      <p className="text-sm text-ink">{message}</p>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          Try again
        </Button>
      )}
    </Card>
  );
}

export function FieldError({ id, message }) {
  if (!message) return null;
  return (
    <p id={id} role="alert" className="mt-1 text-xs text-bad">
      {message}
    </p>
  );
}

export function PasswordStrengthMeter({ password = '' }) {
  const checks = [
    password.length >= 10,
    /[A-Z]/.test(password),
    /[a-z]/.test(password),
    /[0-9]/.test(password),
    /[^A-Za-z0-9]/.test(password),
  ];
  const score = checks.filter(Boolean).length;
  const labels = ['Too weak', 'Weak', 'Fair', 'Good', 'Strong', 'Very strong'];
  const colors = ['bg-bad', 'bg-bad', 'bg-warning', 'bg-warning', 'bg-good', 'bg-good'];

  return (
    <div className="mt-2 space-y-1">
      <div className="flex gap-1">
        {[0, 1, 2, 3, 4].map((idx) => (
          <div
            key={idx}
            className={`h-1.5 flex-1 rounded-full transition-colors ${
              idx < score ? colors[score] : 'bg-surface-2'
            }`}
          />
        ))}
      </div>
      <p className="text-xs text-soft-ink">
        Strength: <span className="font-medium text-ink">{labels[score]}</span> (min 10 chars,
        uppercase, lowercase, number)
      </p>
    </div>
  );
}

export function GateJourneyTracker({ gates = [] }) {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
      {gates.map((g) => {
        const Icon =
          g.status === 'completed' ? CheckCircle2 : g.status === 'in_progress' ? Clock : Circle;
        const color =
          g.status === 'completed'
            ? 'text-good border-good/40 bg-good/10'
            : g.status === 'in_progress'
              ? 'text-clay border-clay/40 bg-clay/10'
              : 'text-soft-ink border-hairline bg-sand';
        return (
          <div key={g.key} className={`rounded-2xl border p-3.5 space-y-1.5 ${color}`}>
            <div className="flex items-center justify-between">
              <span className="text-[11px] nav-caps opacity-90">Gate {g.gate}</span>
              <Icon className="h-4 w-4" />
            </div>
            <p className="text-sm font-semibold text-ink">{g.title}</p>
            <p className="text-xs text-soft-ink line-clamp-2">{g.detail}</p>
          </div>
        );
      })}
    </div>
  );
}
