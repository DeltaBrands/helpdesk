// @ts-check
const BASE = 'http://helpdesk.localhost:8000';

async function loginAsAdmin(page) {
  await page.goto(`${BASE}/login`);
  // Frappe login form: #login_email, #login_password, .btn-login
  await page.waitForSelector('#login_email', { timeout: 15000 });
  await page.fill('#login_email', 'Administrator');
  await page.fill('#login_password', 'admin');
  await Promise.all([
    page.waitForLoadState('networkidle').catch(() => {}),
    page.click('.btn-login'),
  ]);
  // Wait until we leave /login
  await page.waitForFunction(() => !location.pathname.startsWith('/login'), null, { timeout: 20000 }).catch(() => {});
}

async function apiLogin(request) {
  const resp = await request.post(`${BASE}/api/method/login`, {
    form: { usr: 'Administrator', pwd: 'admin' },
  });
  if (!resp.ok()) throw new Error(`Login failed: ${resp.status()}`);
  return resp;
}

module.exports = { loginAsAdmin, apiLogin, BASE };
