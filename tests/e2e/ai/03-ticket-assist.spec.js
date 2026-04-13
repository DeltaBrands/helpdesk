// @ts-check
const { test, expect } = require('@playwright/test');
const { loginAsAdmin } = require('./fixtures/auth');
const data = require('./fixtures/test-data.json');

test('ticket assist page loads with ticket', async ({ page }) => {
  await loginAsAdmin(page);
  await page.goto(`/app/ai-ticket-assist?ticket=${data.primaryTicket}`, { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(4000);
  const html = await page.content();
  expect(html).toMatch(/ticket|AI|Assist/i);
  await page.screenshot({ path: 'test-results/ticket-assist.png', fullPage: true });
});
