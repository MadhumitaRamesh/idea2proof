import { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import {
  Award,
  Bell,
  ChevronDown,
  Compass,
  CreditCard,
  Handshake,
  LayoutDashboard,
  Lightbulb,
  LogIn,
  LogOut,
  Settings,
  ShieldCheck,
  UserPlus,
} from 'lucide-react';
import { getHomePathForRole, useAuth } from '../context/AuthContext';
import { ThemeSwitcher } from '../context/ThemeContext';
import { Button } from './ui';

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

function getInitials(name = '') {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return 'U';
  return parts
    .slice(0, 2)
    .map((p) => p[0])
    .join('')
    .toUpperCase();
}

export function AppShell({ children, unreadCount = 0 }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const navItems = getNavForRole(user?.role);
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef(null);

  useEffect(() => {
    if (!menuOpen) return undefined;
    const onOutside = (e) => {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        setMenuOpen(false);
      }
    };
    const onEscape = (e) => {
      if (e.key === 'Escape') setMenuOpen(false);
    };
    document.addEventListener('mousedown', onOutside);
    document.addEventListener('keydown', onEscape);
    return () => {
      document.removeEventListener('mousedown', onOutside);
      document.removeEventListener('keydown', onEscape);
    };
  }, [menuOpen]);

  const handleLogout = async () => {
    setMenuOpen(false);
    const redirectPath = await logout();
    navigate(redirectPath, { replace: true });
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
              {user ? `${user.role.replace('_', ' ')} workspace` : 'Public Explorer'}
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
          {user ? (
            <>
              <div className="px-2">
                <p className="text-sm font-medium truncate">{user.full_name}</p>
                <p className="text-xs text-soft-ink truncate">{user.email}</p>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                className="w-full flex items-center gap-2 rounded-full px-4 py-2 text-xs nav-caps text-soft-ink hover:text-ink hover:bg-sand"
              >
                <LogOut className="h-3.5 w-3.5" />
                Sign out
              </button>
            </>
          ) : (
            <div className="space-y-2">
              <Link to="/login" className="block">
                <Button variant="secondary" size="sm" className="w-full">
                  <LogIn className="h-3.5 w-3.5" /> Sign in
                </Button>
              </Link>
              <Link to="/signup" className="block">
                <Button size="sm" className="w-full">
                  <UserPlus className="h-3.5 w-3.5" /> Sign up
                </Button>
              </Link>
            </div>
          )}
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 pb-20 md:pb-0">
        <header className="sticky top-0 z-30 border-b border-hairline bg-sand/90 backdrop-blur-md px-4 md:px-8 h-16 flex items-center justify-between gap-2">
          <Link to="/" className="md:hidden font-serif text-xl shrink-0">
            Idea2<span className="italic text-clay">Proof</span>
          </Link>
          <div className="hidden md:block text-xs nav-caps text-soft-ink">
            Prove demand before you build
          </div>

          <div className="flex items-center gap-2">
            {user && (
              <Link
                to="/notifications"
                aria-label="Notifications"
                className="relative rounded-full border border-hairline bg-surface p-2 text-ink hover:opacity-80"
              >
                <Bell className="h-4 w-4" />
                {unreadCount > 0 && (
                  <span className="absolute -top-1 -right-1 h-4 min-w-[16px] rounded-full bg-accent text-accent-contrast text-[10px] flex items-center justify-center px-1">
                    {unreadCount}
                  </span>
                )}
              </Link>
            )}

            <ThemeSwitcher compact />

            {user ? (
              <div className="relative" ref={menuRef}>
                <button
                  type="button"
                  aria-label="Account menu"
                  aria-expanded={menuOpen}
                  aria-haspopup="menu"
                  onClick={() => setMenuOpen((o) => !o)}
                  className="inline-flex items-center gap-1.5 rounded-full border border-hairline bg-surface pl-1.5 pr-2.5 py-1 text-xs text-ink hover:border-ink/40"
                >
                  <span className="h-7 w-7 rounded-full bg-ink text-sand text-xs font-semibold inline-flex items-center justify-center">
                    {getInitials(user.full_name)}
                  </span>
                  <span className="hidden sm:inline max-w-[120px] truncate font-medium">
                    {user.full_name}
                  </span>
                  <ChevronDown className="h-3.5 w-3.5 text-soft-ink" />
                </button>

                {menuOpen && (
                  <div
                    role="menu"
                    className="absolute right-0 mt-2 w-60 rounded-2xl border border-hairline bg-surface shadow-lifted p-2 space-y-1 z-50"
                  >
                    <div className="px-3 py-2 border-b border-hairline">
                      <p className="text-sm font-medium text-ink truncate">{user.full_name}</p>
                      <p className="text-xs text-soft-ink truncate">{user.email}</p>
                      <p className="text-[10px] nav-caps text-clay mt-0.5">
                        {user.role.replace('_', ' ')}
                      </p>
                    </div>
                    <Link
                      to={getHomePathForRole(user.role)}
                      role="menuitem"
                      onClick={() => setMenuOpen(false)}
                      className="flex items-center gap-2 rounded-xl px-3 py-2 text-sm text-ink hover:bg-sand"
                    >
                      <LayoutDashboard className="h-4 w-4 text-soft-ink" />
                      My workspace
                    </Link>
                    <Link
                      to="/settings"
                      role="menuitem"
                      onClick={() => setMenuOpen(false)}
                      className="flex items-center gap-2 rounded-xl px-3 py-2 text-sm text-ink hover:bg-sand"
                    >
                      <Settings className="h-4 w-4 text-soft-ink" />
                      Profile & Settings
                    </Link>
                    <button
                      type="button"
                      role="menuitem"
                      onClick={handleLogout}
                      className="w-full flex items-center gap-2 rounded-xl px-3 py-2 text-sm text-bad hover:bg-sand text-left"
                    >
                      <LogOut className="h-4 w-4" />
                      Sign out
                    </button>
                  </div>
                )}
              </div>
            ) : (
              <div className="flex items-center gap-1.5">
                <Link to="/login">
                  <Button variant="ghost" size="sm">
                    Sign in
                  </Button>
                </Link>
                <Link to="/signup" className="hidden sm:inline-block">
                  <Button size="sm">Sign up</Button>
                </Link>
              </div>
            )}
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
