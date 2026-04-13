// @ts-check
const { test, expect, request } = require('@playwright/test');
const data = require('./fixtures/test-data.json');

const BASE = data.baseURL;

async function authed() {
  const ctx = await request.newContext({ baseURL: BASE });
  const r = await ctx.post('/api/method/login', { form: { usr: 'Administrator', pwd: 'admin' } });
  expect(r.ok(), 'login').toBeTruthy();
  return ctx;
}

test.describe('API Smoke', () => {
  test('list_templates returns >=3', async () => {
    const ctx = await authed();
    const r = await ctx.post('/api/method/helpdesk.llm_prompt_library.list_templates');
    expect(r.status()).toBe(200);
    const j = await r.json();
    expect(Array.isArray(j.message)).toBe(true);
    expect(j.message.length).toBeGreaterThanOrEqual(3);
  });

  test('list_agents returns >=2', async () => {
    const ctx = await authed();
    const r = await ctx.post('/api/method/helpdesk.agent_builder.api.list_agents');
    expect(r.status()).toBe(200);
    const j = await r.json();
    expect(j.message.length).toBeGreaterThanOrEqual(2);
  });

  test('list_tools returns >=17', async () => {
    const ctx = await authed();
    const r = await ctx.post('/api/method/helpdesk.agent_builder.api.list_tools');
    expect(r.status()).toBe(200);
    const j = await r.json();
    expect(j.message.length).toBeGreaterThanOrEqual(17);
  });

  test('list_kbs returns array', async () => {
    const ctx = await authed();
    const r = await ctx.post('/api/method/helpdesk.rag.api.list_kbs');
    expect(r.status()).toBe(200);
    const j = await r.json();
    expect(Array.isArray(j.message)).toBe(true);
    expect(j.message.length).toBeGreaterThanOrEqual(1);
  });

  test('list_sessions returns array', async () => {
    const ctx = await authed();
    const r = await ctx.post('/api/method/helpdesk.chat.api.list_sessions');
    expect(r.status()).toBe(200);
    const j = await r.json();
    expect(Array.isArray(j.message)).toBe(true);
  });
});
