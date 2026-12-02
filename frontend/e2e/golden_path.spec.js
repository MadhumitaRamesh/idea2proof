import { test, expect } from '@playwright/test';

const API = process.env.E2E_API_URL || 'http://localhost:8000/api/v1';

test('Golden path: landing, founder signup, mock payment, idea creation, admin approval, voting, verdict, doc verify, funds, partner intro', async ({
  page,
  request,
}) => {
  const errors = [];
  page.on('console', (msg) => {
    if (msg.type() === 'error') errors.push(msg.text());
  });

  // 1. Landing page renders cleanly with live API numbers and plans
  await page.goto('/');
  await expect(page.getByText(/Prove it before you/i)).toBeVisible();
  await expect(page.getByText(/Simple monthly pricing in INR/i)).toBeVisible();

  // 2. Founder signs up through UI & verifies dual OTP
  const uniq = Date.now().toString().slice(-6);
  const founderEmail = `e2e.founder.${uniq}@example.com`;
  const founderPhone = `+9198${uniq}99`;

  await page.goto('/signup');
  await page.fill('#su-name', 'E2E Founder');
  await page.fill('#su-phone', founderPhone);
  await page.fill('#su-email', founderEmail);
  await page.fill('#su-city', 'Chennai');
  await page.fill('#su-state', 'Tamil Nadu');
  await page.fill('#su-pass', 'StrongE2EPass1');
  await page.click('button[type="submit"]');

  await expect(page).toHaveURL(/verify-otp/);
  const otpHints = await page.locator('text=/Test mode:/i').allTextContents();
  expect(otpHints.length).toBeGreaterThan(0);

  // Extract sandbox OTPs rendered on page
  const emailHint = await page.locator('text=/email caught locally.*Code:/i').textContent();
  const phoneHint = await page.locator('text=/SMS.*Code:/i').textContent();
  const emailCode = emailHint.match(/(\d{6})/)[1];
  const phoneCode = phoneHint.match(/(\d{6})/)[1];

  await page.fill('#otp-email', emailCode);
  await page.locator('button:has-text("Verify")').first().click();
  await page.fill('#otp-phone', phoneCode);
  await page.locator('button:has-text("Verify")').last().click();

  await expect(page).toHaveURL(/\/founder/);

  // 3. Founder pays for Pro plan (mock sandbox)
  await page.goto('/billing');
  await page.locator('button:has-text("Pay ₹499")').click();
  await expect(page.getByText(/Active · Pro/i)).toBeVisible({ timeout: 10_000 });

  // 4. Founder creates an idea via Idea Wizard & submits
  await page.goto('/founder/ideas/new');
  await page.fill('#iw-title', `E2E Palm Jaggery Granola ${uniq}`);
  await page.fill(
    '#iw-problem',
    'Most store-bought breakfast granolas in India are packed with refined white sugar and imported oats.'
  );
  await page.fill(
    '#iw-solution',
    'Crisp sprouted ragi and roasted peanut granola sweetened with Tirunelveli palm jaggery and dried mango.'
  );
  await page.click('button:has-text("Next: Variants & Media")');
  await page.click('button:has-text("Next: Test Plan")');
  await page.click('button:has-text("Submit for moderation")');
  await expect(page).toHaveURL(/\/founder$/);

  // 5. Admin approves idea + adds synthetic responses + fast-forwards verdict, approves PAN & doc
  const adminLogin = await request.post(`${API}/auth/login`, {
    data: { email: 'admin@idea2proof.dev', password: 'AdminProof123' },
  });
  expect(adminLogin.ok()).toBeTruthy();
  const adminToken = (await adminLogin.json()).access_token;
  const adminHeaders = { Authorization: `Bearer ${adminToken}` };

  const modQueue = await request.get(`${API}/admin/moderation/ideas?state=submitted`, {
    headers: adminHeaders,
  });
  const submitted = (await modQueue.json()).items.find((i) => i.title.includes(uniq));
  expect(submitted).toBeTruthy();
  const ideaId = submitted.id;

  const appr = await request.post(`${API}/admin/moderation/ideas/${ideaId}/decision`, {
    headers: adminHeaders,
    data: { decision: 'approve', note: 'Approved in E2E' },
  });
  expect(appr.ok()).toBeTruthy();

  // Add 35 synthetic "go" responses & fast-forward to verdict_ready
  const syn = await request.post(`${API}/admin/demo/ideas/${ideaId}/synthetic-responses`, {
    headers: adminHeaders,
    data: { count: 35, profile: 'go' },
  });
  expect(syn.ok()).toBeTruthy();
  const ff = await request.post(`${API}/admin/demo/ideas/${ideaId}/fast-forward`, {
    headers: adminHeaders,
  });
  expect((await ff.json()).verdict).toBe('Go');

  // 6. Founder views Results & saves Financial Plan
  await page.goto(`/founder/ideas/${ideaId}/results`);
  await expect(page.getByText(/Price Discovery Lab/i)).toBeVisible();
  await page.click('button:has-text("Save Financial Plan")');

  // 7. Founder submits PAN, uploads compliance PDF, checks funds via /mock-aa, generates Pitch PDF
  await page.goto('/settings');
  await page.fill('#pan-input', 'ABCPF1234K');
  await page.fill('#pan-name', 'E2E Founder');
  await Promise.all([
    page.waitForResponse((res) => res.url().includes('/founders/pan') && res.status() < 400),
    page.click('button:has-text("Submit PAN")'),
  ]);

  // Admin approves founder PAN
  const fq = await request.get(`${API}/admin/founders?status_filter=pending`, {
    headers: adminHeaders,
  });
  const prof = (await fq.json()).items.find((p) => p.email === founderEmail);
  await request.post(`${API}/admin/founders/${prof.profile_id}/decision`, {
    headers: adminHeaders,
    data: { decision: 'approved' },
  });

  // Upload compliance PDF via founder token & approve via admin
  const founderToken = await page.evaluate(() => localStorage.getItem('i2p_access_token'));
  const docUp = await request.post(`${API}/documents/ideas/${ideaId}`, {
    headers: { Authorization: `Bearer ${founderToken}` },
    multipart: {
      doc_type: 'Udyam Registration',
      file: {
        name: 'udyam.pdf',
        mimeType: 'application/pdf',
        buffer: Buffer.from('%PDF-1.4\n%e2e\n%%EOF'),
      },
    },
  });
  const docId = (await docUp.json()).document.id;
  await request.post(`${API}/documents/${docId}/review`, {
    headers: adminHeaders,
    data: { decision: 'approved', note: 'Verified in E2E' },
  });

  // Check funds on /mock-aa
  await page.goto(`/mock-aa?ideaId=${ideaId}`);
  await page.click('button:has-text("Approve consent")');
  await expect(page).toHaveURL(new RegExp(`/founder/ideas/${ideaId}/funding`));
  await page.click('button:has-text("Generate Pitch Pack PDF")');
  await expect(page.getByText(/Partner visible/i)).toBeVisible({ timeout: 10_000 });

  // 8. Partner requests introduction & Founder accepts
  const pLogin = await request.post(`${API}/auth/login`, {
    data: { email: 'partner1@idea2proof.dev', password: 'PartnerProof123' },
  });
  const pToken = (await pLogin.json()).access_token;
  const introReq = await request.post(`${API}/introductions`, {
    headers: { Authorization: `Bearer ${pToken}` },
    data: {
      idea_id: ideaId,
      message: 'Strong demand score in bakery/food — would love an intro call.',
    },
  });
  expect(introReq.ok()).toBeTruthy();

  await page.goto(`/founder/ideas/${ideaId}/intros`);
  await page.click('button:has-text("Accept & share contact")');
  await expect(page.getByText(/accepted/i).first()).toBeVisible();

  expect(errors).toEqual([]);
});
