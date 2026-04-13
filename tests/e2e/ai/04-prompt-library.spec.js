// @ts-check
const { test, expect } = require('@playwright/test');
const { loginAsAdmin } = require('./fixtures/auth');

test('prompt library shows seed templates', async ({ page }) => {
  await loginAsAdmin(page);
  await page.goto('/app/ai-prompt-library', { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(4000);
  const body = await page.locator('body').innerText();
  expect(body).toMatch(/Duygu|Ozet|Yanit|Prompt/i);
  await page.screenshot({ path: 'test-results/prompt-library.png', fullPage: true });
});
