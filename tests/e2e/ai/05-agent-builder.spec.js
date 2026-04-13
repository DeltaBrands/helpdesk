// @ts-check
const { test, expect } = require('@playwright/test');
const { loginAsAdmin } = require('./fixtures/auth');

test('agent builder shows seed agents', async ({ page }) => {
  await loginAsAdmin(page);
  await page.goto('/app/ai-agent-builder', { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(4000);
  const body = await page.locator('body').innerText();
  expect(body).toMatch(/Agent|Triage|Document/i);
  await page.screenshot({ path: 'test-results/agent-builder.png', fullPage: true });
});
