// @ts-check
const { test, expect } = require('@playwright/test');
const { loginAsAdmin } = require('./fixtures/auth');

test('knowledge base page loads', async ({ page }) => {
  await loginAsAdmin(page);
  await page.goto('/app/ai-knowledge-base', { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(4000);
  const body = await page.locator('body').innerText();
  expect(body).toMatch(/TemizEl|Knowledge|KB|Bilgi/i);
  await page.screenshot({ path: 'test-results/kb.png', fullPage: true });
});
