// @ts-check
const { test, expect } = require('@playwright/test');
const { loginAsAdmin } = require('./fixtures/auth');

test('ai-dashboard renders feature cards', async ({ page }) => {
  await loginAsAdmin(page);
  await page.goto('/app/ai-dashboard', { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(3000);
  const cards = page.locator('.feature-card');
  const count = await cards.count();
  expect(count, 'feature card count').toBeGreaterThanOrEqual(8);
  await page.screenshot({ path: 'test-results/ai-dashboard.png', fullPage: true });
});
