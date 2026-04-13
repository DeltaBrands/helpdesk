// @ts-check
const { test, expect } = require('@playwright/test');
const { loginAsAdmin } = require('./fixtures/auth');

test('ai chat page loads', async ({ page }) => {
  await loginAsAdmin(page);
  await page.goto('/app/ai-chat', { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(4000);
  const body = await page.locator('body').innerText();
  expect(body).toMatch(/Chat|Sohbet|Yeni/i);
  await page.screenshot({ path: 'test-results/ai-chat.png', fullPage: true });
});
