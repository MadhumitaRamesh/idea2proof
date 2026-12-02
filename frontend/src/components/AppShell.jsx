import { Link, NavLink, useNavigate } from 'react-router-dom';
import {
  Bell,
  Compass,
  CreditCard,
  Award,
  LayoutDashboard,
  Lightbulb,
  LogOut,
  Moon,
  Settings,
  ShieldCheck,
  Sun,
  Handshake,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

function getNavForRole(role) {
  if (role === 'founder') {
    return [
      { to: '/founder', label: 'Dashboard', icon: LayoutDashboard },
      { to: '/founder/ideas/new', label: 'New Idea', icon: Lightbulb },
      { to: '/explore', label: 'Explore', icon: Compass },
      { to: '/rewards', label: 'Rewards', icon: Award },
      { to: '/billing', label: 'Plans & Billing', icon: CreditCard },
      { to: '/settings', label: 'Settings', icon: Settings },
    ];
  }
  if (role === 'voter') {
    return [
      { to: '/explore', label: 'Explore', icon: Compass },
      { to: '/rewards', label: 'Rewards', icon: Award },
      { to: '/settings', label: 'Settings', icon: Settings },
    ];
  }
  if (role === 'partner') {
    return [
      { to: '/partner', label: 'Partner Hub', icon: Handshake },
      { to: '/settings', label: 'Settings', icon: Settings },
    ];
  }
  if (['super_admin', 'verifier', 'moderator'].includes(role)) {
    return [
      { to: '/admin', label: 'Admin Console', icon: ShieldCheck },
      { to: '/settings', label: 'Settings', icon: Settings },
    ];
  }
  return [{ to: '/explore', label: 'Explore', icon: Compass }];
}

export function AppShell({ children, dark, onToggleDark, unreadCount = 0 }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const navItems = getNavForRole(user?.role);

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  return (
    <div className="min-h-screen bg-sand text-ink flex flex-col md:flex-row">
      {/* Desktop Left Rail */}
      <aside
        aria-label="Primary navigation"
        className="hidden md:flex md:w-64 md:flex-col md:border-r border-hairline bg-surface/60 px-5 py-6 justify-between shrink-0"
      >
        <div className="space-y-8">
          <Link to="/" className="block">
            <span className="font-serif text-2xl tracking-tight">
              Idea2<span className="italic text-clay">Proof</span>
            </span>
            <p className="text-[11px] nav-caps text-soft-ink mt-0.5">
              {user?.role?.replace('_', ' ')} workspace
            </p>
          </Link>

          <nav className="space-y-1.5">
            {navItems.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === '/founder' || item.to === '/admin' || item.to === '/partner'}
                  className={({ isActive }) =>
                    `flex items-center gap-3 rounded-full px-4 py-2.5 text-sm transition-colors ${
                      isActive
                        ? 'bg-ink text-sand font-medium'
                        : 'text-soft-ink hover:text-ink hover:bg-sand'
                    }`
                  }
                >
                  <Icon className="h-4 w-4" />
                  <span>{item.label}</span>
                </NavLink>
              );
            })}
          </nav>
        </div>

        <div className="space-y-3 border-t border-hairline pt-4">
          <div className="px-2">
            <p className="text-sm font-medium truncate">{user?.full_name}</p>
            <p className="text-xs text-soft-ink truncate">{user?.email}</p>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className="w-full flex items-center gap-2 rounded-full px-4 py-2 text-xs nav-caps text-soft-ink hover:text-ink hover:bg-sand"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign out
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 pb-20 md:pb-0">
        <header className="sticky top-0 z-30 border-b border-hairline bg-sand/90 backdrop-blur-md px-4 md:px-8 h-16 flex items-center justify-between">
          <Link to="/" className="md:hidden font-serif text-xl">
            Idea2<span className="italic text-clay">Proof</span>
          </Link>
          <div className="hidden md:block text-xs nav-caps text-soft-ink">
            Prove demand before you build
          </div>
          <div className="flex items-center gap-2">
            <Link
              to="/notifications"
              aria-label="Notifications"
              className="relative rounded-full border border-hairline bg-surface p-2 text-ink hover:opacity-80"
            >
              <Bell className="h-4 w-4" />
              {unreadCount > 0 && (
                <span className="absolute -top-1 -right-1 h-4 min-w-[16px] rounded-full bg-clay text-white text-[10px] flex items-center justify-center px-1">
                  {unreadCount}
                </span>
              )}
            </Link>
            <button
              type="button"
              onClick={onToggleDark}
              aria-label="Toggle color theme"
              className="rounded-full border border-hairline bg-surface p-2 text-ink hover:opacity-80"
            >
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
          </div>
        </header>

        <main className="flex-1 max-w-[1280px] w-full mx-auto px-4 md:px-8 py-8">{children}</main>
      </div>

      {/* Mobile Bottom Tab Bar */}
      <nav
        aria-label="Mobile navigation"
        className="md:hidden fixed bottom-0 inset-x-0 z-40 border-t border-hairline bg-sand/95 backdrop-blur-md px-2 py-2 flex justify-around"
      >
        {navItems.slice(0, 5).map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `flex flex-col items-center gap-0.5 px-2 py-1 rounded-xl text-[11px] ${
                  isActive ? 'text-clay font-semibold' : 'text-soft-ink'
                }`
              }
            >
              <Icon className="h-4 w-4" />
              <span className="truncate max-w-[64px]">{item.label}</span>
            </NavLink>
          );
        })}
      </nav>
    </div>
  );
}
