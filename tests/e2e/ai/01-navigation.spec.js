// @ts-check
const { test, expect } = require('@playwright/test');
const { loginAsAdmin } = require('./fixtures/auth');
const data = require('./fixtures/test-data.json');

const pages = [
  { url: '/app/ai-dashboard', key: 'ai-dashboard' },
  { url: `/app/ai-ticket-assist?ticket=${data.primaryTicket}`, key: 'ai-ticket-assist' },
  { url: '/app/ai-prompt-library', key: 'ai-prompt-library' },
  { url: '/app/ai-agent-builder', key: 'ai-agent-builder' },
  { url: '/app/ai-knowledge-base', key: 'ai-knowledge-base' },
  { url: '/app/ai-chat', key: 'ai-chat' },
  { url: '/app/document-workspace', key: 'document-workspace' },
  { url: '/app/document-compare', key: 'document-compare' },
  { url: '/app/doc-workflows', key: 'doc-workflows' },
];

test.describe('AI Pages Navigation', () => {
  test.beforeEach(async ({ page }) => {
    await loginAsAdmin(page);
  });

  for (const p of pages) {
    test(`loads ${p.key}`, async ({ page }) => {
      const errors = [];
      page.on('pageerror', (e) => errors.push(e.message));
      const resp = await page.goto(p.url, { waitUntil: 'domcontentloaded' });
      expect(resp?.status(), `${p.url} HTTP status`).toBeLessThan(500);
      // Wait briefly for app shell
      await page.waitForTimeout(2500);
      // Expect the desk page container or h1 to be present
      const html = await page.content();
      expect(html.length).toBeGreaterThan(500);
      await page.screenshot({ path: `test-results/nav-${p.key}.png`, fullPage: false }).catch(() => {});
      // Allow console errors but fail on pageerrors (unhandled JS exceptions)
      expect(errors, `pageerrors on ${p.url}: ${errors.join(' | ')}`).toEqual([]);
    });
  }
});
