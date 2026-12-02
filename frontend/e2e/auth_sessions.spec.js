import { test, expect } from '@playwright/test';

const BASE = process.env.E2E_BASE_URL || 'http://127.0.0.1:5173';

test.describe('Authentication, sessions, return-to redirects, and cross-tab logout (R5)', () => {
  test('Unauthenticated /explore never shows Sign out and shows Sign in / Sign up', async ({
    page,
  }) => {
    await page.goto(`${BASE}/explore`);
    await page.waitForLoadState('networkidle');

    await expect(page.getByRole('button', { name: /sign out/i })).toHaveCount(0);
    await expect(page.getByRole('link', { name: /sign in/i }).first()).toBeVisible();
    await expect(page.getByRole('link', { name: /sign up/i }).first()).toBeVisible();
  });

  test('Protected route preserves return-to destination across login', async ({ page }) => {
    await page.goto(`${BASE}/founder/ideas/new`);
    await page.waitForURL(/\/login/, { timeout: 10000 });

    await page.fill('input[type="email"]', 'founder1@idea2proof.dev');
    await page.fill('input[type="password"]', 'FounderProof123');
    await page.click('button[type="submit"]');

    // Should return directly to /founder/ideas/new
    await page.waitForURL(/\/founder\/ideas\/new/, { timeout: 15000 });
    await expect(page.getByRole('heading', { name: /Prepare your demand test/i })).toBeVisible();
  });

  test('Avatar menu sign-out works on mobile (375px) and propagates across open tabs', async ({
    browser,
  }) => {
    const context = await browser.newContext({ viewport: { width: 375, height: 812 } });
    const tab1 = await context.newPage();
    const tab2 = await context.newPage();

    // Sign in as founder on tab 1
    await tab1.goto(`${BASE}/login`);
    await tab1.fill('input[type="email"]', 'founder1@idea2proof.dev');
    await tab1.fill('input[type="password"]', 'FounderProof123');
    await tab1.click('button[type="submit"]');
    await tab1.waitForURL(/\/founder$/, { timeout: 15000 });

    // Open founder dashboard on tab 2 — should be authenticated
    await tab2.goto(`${BASE}/founder`);
    await tab2.waitForLoadState('networkidle');
    await expect(tab2.getByText(/Your 6-Gate Journey/i)).toBeVisible();

    // Open mobile account menu on tab 1 and click Sign out
    await tab1.getByRole('button', { name: /account menu/i }).click();
    await tab1.getByRole('menuitem', { name: /sign out/i }).click();
    await tab1.waitForURL(/\/login/, { timeout: 10000 });

    // Tab 2 should immediately react to BroadcastChannel / storage logout and redirect to /login
    await tab2.waitForURL(/\/login/, { timeout: 10000 });

    await context.close();
  });

  test('Role redirects send partner to /partner and non-admin opening /admin sees Not Allowed', async ({
    page,
  }) => {
    await page.goto(`${BASE}/login`);
    await page.fill('input[type="email"]', 'partner1@idea2proof.dev');
    await page.fill('input[type="password"]', 'PartnerProof123');
    await page.click('button[type="submit"]');
    await page.waitForURL(/\/partner$/, { timeout: 15000 });
    await expect(page.getByText(/Partner Deal Flow/i)).toBeVisible();

    // Navigating to /admin as partner shows friendly Not Allowed page
    await page.goto(`${BASE}/admin`);
    await expect(page.getByRole('heading', { name: /Access not allowed/i })).toBeVisible();
  });
});
