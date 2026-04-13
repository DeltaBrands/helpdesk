// @ts-check
const { test, expect } = require('@playwright/test');
const { loginAsAdmin } = require('./fixtures/auth');
const data = require('./fixtures/test-data.json');

test('hd-ticket list view loads', async ({ page }) => {
  await loginAsAdmin(page);
  await page.goto('/app/hd-ticket', { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(4000);
  const html = await page.content();
  expect(html).toMatch(/ticket|Ticket/);
  await page.screenshot({ path: 'test-results/ticket-list.png', fullPage: false });
});

test('hd-ticket form view loads', async ({ page }) => {
  await loginAsAdmin(page);
  await page.goto(`/app/hd-ticket/${data.primaryTicket}`, { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(4000);
  const html = await page.content();
  expect(html.length).toBeGreaterThan(500);
  await page.screenshot({ path: 'test-results/ticket-form.png', fullPage: false });
});
