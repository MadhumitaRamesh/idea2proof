import fs from 'node:fs';
import path from 'node:path';
import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

const BASE = process.env.E2E_BASE_URL || 'http://127.0.0.1:5173';
const API = process.env.E2E_API_URL || 'http://127.0.0.1:8000/api/v1';
const SHOT_DIR = path.resolve(process.cwd(), '..', 'docs', 'screenshots');

fs.mkdirSync(SHOT_DIR, { recursive: true });

async function setTheme(page, mode) {
  await page.evaluate((m) => {
    localStorage.setItem('i2p_theme', m);
    if (m === 'dark') {
      document.documentElement.classList.add('dark');
      document.documentElement.style.colorScheme = 'dark';
    } else if (m === 'light') {
      document.documentElement.classList.remove('dark');
      document.documentElement.style.colorScheme = 'light';
    }
  }, mode);
  await page.waitForTimeout(200);
}

async function assertWcagContrast(page, label) {
  const results = await new AxeBuilder({ page }).withRules(['color-contrast']).analyze();
  const violations = results.violations || [];
  if (violations.length > 0) {
    const details = violations
      .flatMap((v) =>
        v.nodes.map(
          (n) =>
            `${v.id} [${n.target.join(' ')}]: ${n.failureSummary} (html: ${n.html.slice(0, 140)})`
        )
      )
      .join('\n');
    expect(violations, `WCAG AA contrast violations on ${label}:\n${details}`).toEqual([]);
  }
}

async function loginViaUi(page, email, password) {
  await page.goto(`${BASE}/login`);
  await page.fill('input[type="email"]', email);
  await page.fill('input[type="password"]', password);
  await page.click('button[type="submit"]');
  await page.waitForURL((url) => !url.pathname.endsWith('/login'), { timeout: 15000 });
  await page.waitForLoadState('networkidle');
}

test.describe('Dark mode, 3-way theme toggle, and WCAG AA contrast across all pages', () => {
  test('Theme persists with no flash before paint and supports Light / Dark / System', async ({
    page,
  }) => {
    await page.goto(`${BASE}/`);
    await page.waitForLoadState('networkidle');

    // Click Dark button in ThemeSwitcher
    await page.getByRole('button', { name: 'Use Dark theme' }).click();
    await expect(page.locator('html')).toHaveClass(/dark/);
    const stored = await page.evaluate(() => localStorage.getItem('i2p_theme'));
    expect(stored).toBe('dark');

    // Reload and verify dark class is already set immediately at domcontentloaded (no FOUC)
    await page.reload({ waitUntil: 'domcontentloaded' });
    const hasDarkImmediately = await page.evaluate(() =>
      document.documentElement.classList.contains('dark')
    );
    expect(hasDarkImmediately).toBe(true);

    // Switch back to Light and System
    await page.getByRole('button', { name: 'Use Light theme' }).click();
    await expect(page.locator('html')).not.toHaveClass(/dark/);
    await page.getByRole('button', { name: 'Use System theme' }).click();
    expect(await page.evaluate(() => localStorage.getItem('i2p_theme'))).toBe('system');
  });

  test('Public and auth pages pass WCAG AA contrast in light and dark modes', async ({ page }) => {
    const publicRoutes = [
      { path: '/', name: 'landing', capture: true },
      { path: '/explore', name: 'explore', capture: true },
      { path: '/login', name: 'login', capture: false },
      { path: '/signup', name: 'signup', capture: false },
      { path: '/admin/login', name: 'admin-login', capture: false },
      { path: '/this-page-does-not-exist', name: 'not-found', capture: false },
    ];

    for (const r of publicRoutes) {
      await page.goto(`${BASE}${r.path}`);
      await page.waitForLoadState('networkidle');

      await setTheme(page, 'light');
      await assertWcagContrast(page, `${r.name} (light)`);
      if (r.capture) {
        await page.screenshot({
          path: path.join(SHOT_DIR, `${r.name}-light.png`),
          fullPage: false,
        });
      }

      await setTheme(page, 'dark');
      await assertWcagContrast(page, `${r.name} (dark)`);
      if (r.capture) {
        await page.screenshot({ path: path.join(SHOT_DIR, `${r.name}-dark.png`), fullPage: false });
      }
    }
  });

  test('Flagship founder workspace (Dashboard, Results, Compliance, Funding) passes WCAG AA contrast in light & dark', async ({
    page,
    request,
  }) => {
    // Get flagship idea ID via API
    const loginRes = await request.post(`${API}/auth/login`, {
      data: { email: 'founder1@idea2proof.dev', password: 'FounderProof123' },
    });
    expect(loginRes.ok()).toBeTruthy();
    const { access_token } = await loginRes.json();
    const ideasRes = await request.get(`${API}/ideas/mine`, {
      headers: { Authorization: `Bearer ${access_token}` },
    });
    const ideas = (await ideasRes.json()).items || [];
    const flagship = ideas.find((i) => i.title.includes('Cold Brew')) || ideas[0];
    expect(flagship).toBeTruthy();

    await loginViaUi(page, 'founder1@idea2proof.dev', 'FounderProof123');

    const founderRoutes = [
      { path: '/founder', name: 'founder-dashboard', capture: true },
      { path: `/founder/ideas/${flagship.id}/results`, name: 'results', capture: true },
      { path: `/founder/ideas/${flagship.id}/compliance`, name: 'compliance', capture: true },
      { path: `/founder/ideas/${flagship.id}/funding`, name: 'funding', capture: true },
      { path: '/billing', name: 'billing', capture: false },
      { path: '/settings', name: 'settings', capture: false },
    ];

    for (const r of founderRoutes) {
      await page.goto(`${BASE}${r.path}`);
      await page.waitForLoadState('networkidle');
      await page.waitForTimeout(400);

      await setTheme(page, 'light');
      await assertWcagContrast(page, `${r.name} (light)`);
      if (r.capture && r.name === 'results') {
        await page.screenshot({
          path: path.join(SHOT_DIR, `${r.name}-light.png`),
          fullPage: false,
        });
      }

      await setTheme(page, 'dark');
      await assertWcagContrast(page, `${r.name} (dark)`);
      if (r.capture) {
        await page.screenshot({ path: path.join(SHOT_DIR, `${r.name}-dark.png`), fullPage: false });
      }
    }
  });

  test('Partner and Admin consoles pass WCAG AA contrast in dark mode', async ({ page }) => {
    await loginViaUi(page, 'partner1@idea2proof.dev', 'PartnerProof123');
    await page.goto(`${BASE}/partner`);
    await page.waitForLoadState('networkidle');
    await setTheme(page, 'dark');
    await assertWcagContrast(page, 'partner (dark)');
    await page.screenshot({ path: path.join(SHOT_DIR, 'partner-dark.png'), fullPage: false });

    // Log in as Super Admin via /admin/login 2FA flow
    await page.goto(`${BASE}/admin/login`);
    await page.fill('input[type="email"]', 'admin@idea2proof.dev');
    await page.fill('input[type="password"]', 'AdminProof123');
    await page.click('button[type="submit"]');
    const otpBadge = page.locator('text=/Admin OTP:/');
    await otpBadge.waitFor({ timeout: 10000 });
    const badgeText = await otpBadge.textContent();
    const code = badgeText.match(/(\d{6})/)?.[1];
    expect(code).toBeTruthy();
    await page.fill('#adm-otp', code);
    await page.click('button[type="submit"]');
    await page.waitForURL(
      (url) => url.pathname.startsWith('/admin') && !url.pathname.includes('/login'),
      {
        timeout: 15000,
      }
    );
    await page.waitForLoadState('networkidle');
    await setTheme(page, 'dark');
    await assertWcagContrast(page, 'admin (dark)');
    await page.screenshot({ path: path.join(SHOT_DIR, 'admin-dark.png'), fullPage: false });
  });
});
