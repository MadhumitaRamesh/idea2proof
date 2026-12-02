import { test, expect } from '@playwright/test';

const BASE = process.env.E2E_BASE_URL || 'http://127.0.0.1:5173';

test.describe('Responsive layout, console health, and Flagship Gate 5 founder journey (R3 & R7)', () => {
  for (const width of [375, 768, 1024, 1440]) {
    test(`No horizontal overflow or console/network errors at ${width}px`, async ({ browser }) => {
      const context = await browser.newContext({ viewport: { width, height: 900 } });
      const page = await context.newPage();

      const consoleErrors = [];
      const failedRequests = [];
      page.on('console', (msg) => {
        if (msg.type() === 'error') consoleErrors.push(msg.text());
      });
      page.on('response', (res) => {
        if (res.status() >= 400 && !res.url().includes('/auth/')) {
          failedRequests.push(`${res.status()} ${res.url()}`);
        }
      });

      for (const route of ['/', '/explore']) {
        await page.goto(`${BASE}${route}`);
        await page.waitForLoadState('networkidle');
        const overflow = await page.evaluate(
          () => document.documentElement.scrollWidth - document.documentElement.clientWidth
        );
        expect(overflow, `Horizontal overflow on ${route} at ${width}px`).toBeLessThanOrEqual(2);
      }

      expect(consoleErrors, `Console errors at ${width}px`).toEqual([]);
      expect(failedRequests, `Failed requests at ${width}px`).toEqual([]);
      await context.close();
    });
  }

  test('Flagship F&B founder walks through Dashboard -> Results -> Compliance (3 doc states) -> Funding Hub', async ({
    page,
  }) => {
    const consoleErrors = [];
    page.on('console', (msg) => {
      if (msg.type() === 'error') consoleErrors.push(msg.text());
    });

    await page.goto(`${BASE}/login`);
    await page.fill('input[type="email"]', 'founder1@idea2proof.dev');
    await page.fill('input[type="password"]', 'FounderProof123');
    await page.click('button[type="submit"]');
    await page.waitForURL(/\/founder$/, { timeout: 15000 });
    await page.waitForLoadState('networkidle');

    // 1. Dashboard shows flagship idea + Demo badge
    await expect(
      page.getByText(/Nilgiri Single-Estate Spiced Cold Brew Concentrate/i).first()
    ).toBeVisible();
    await expect(page.getByText(/Demo data/i).first()).toBeVisible();

    // 2. Click through to Results
    const coldBrewCard = page
      .locator('div')
      .filter({ hasText: 'Nilgiri Single-Estate Spiced Cold Brew Concentrate' })
      .filter({ has: page.getByRole('link', { name: /Results & Lab/i }) })
      .last();
    await coldBrewCard.getByRole('link', { name: /Results & Lab/i }).click();
    await page.waitForURL(/\/results$/, { timeout: 15000 });
    await page.waitForLoadState('networkidle');

    await expect(page.getByText(/Demand Score/i).first()).toBeVisible();
    await expect(page.getByText(/Price Discovery Lab/i)).toBeVisible();
    await expect(page.getByText(/Financial Estimator/i)).toBeVisible();

    // 3. Click through to Compliance & verify all 3 doc states from DB
    await page.getByRole('link', { name: /Next: Compliance Guide/i }).click();
    await page.waitForURL(/\/compliance$/, { timeout: 15000 });
    await page.waitForLoadState('networkidle');

    await expect(page.getByText('approved', { exact: true }).first()).toBeVisible();
    await expect(page.getByText('pending', { exact: true }).first()).toBeVisible();
    await expect(page.getByText('reupload requested', { exact: true }).first()).toBeVisible();

    // 4. Click through to Funding Hub & verify Funds Check + Schemes from DB
    await page.getByRole('link', { name: /Next: Funds & Funding Hub/i }).click();
    await page.waitForURL(/\/funding$/, { timeout: 15000 });
    await page.waitForLoadState('networkidle');

    await expect(page.getByText(/Check available funds/i)).toBeVisible();
    await expect(page.getByText(/AA Sandbox/i)).toBeVisible();
    await expect(page.getByText(/Matching Indian Government Schemes/i)).toBeVisible();
    await expect(page.getByText(/TANSEED/i).first()).toBeVisible();

    expect(consoleErrors).toEqual([]);
  });
});
