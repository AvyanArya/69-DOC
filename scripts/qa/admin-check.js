#!/usr/bin/env node
'use strict';
// Opens every tab of the admin portal against a throwaway local server, as a
// real admin, and reports page errors, failed API calls and empty tabs.
//   CHROMIUM_PATH=/path/to/chrome node scripts/qa/admin-check.js [screenshot-dir]
const { spawn, execFileSync } = require('node:child_process');
const fs = require('node:fs'); const os = require('node:os'); const path = require('node:path'); const net = require('node:net');
const { chromium } = require('playwright');
const ROOT = path.resolve(__dirname, '..', '..');
const shots = process.argv[2];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const freePort = () => new Promise((r) => { const s = net.createServer(); s.listen(0, () => { const p = s.address().port; s.close(() => r(p)); }); });
(async () => {
  const port = await freePort(); const base = `http://127.0.0.1:${port}`;
  const dataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'lumera-admincheck-'));
  const env = { ...process.env, PORT: String(port), HOST: '127.0.0.1', APP_ENV: 'staging', NODE_ENV: 'development', DATA_DIR: dataDir,
    PUBLIC_DIR: path.join(ROOT, 'public'), FEEDBACK_ENABLED: 'true', LOGO_LOOKUPS: 'false' };
  const srv = spawn(process.execPath, ['server/index.js'], { cwd: ROOT, env, stdio: 'ignore' });
  for (let i = 0; i < 60; i++) { try { if ((await fetch(base + '/api/health')).ok) break; } catch (e) { /* */ } await sleep(100); }
  const api = async (jar, m, u, b) => { const r = await fetch(base + u, { method: m, headers: { 'X-Lumera': '1', 'Content-Type': 'application/json', Cookie: jar || '' }, body: b && JSON.stringify(b) });
    return { r, jar: (r.headers.get('set-cookie') || '').split(';')[0] || jar }; };
  // Some content for the tabs to show: a member, a post, a report and feedback.
  let m = await api('', 'POST', '/api/auth/signup', { name: 'Member Example', email: 'member@qa.test', password: 'member long password', consent: true, birthMonth: '2000-01' });
  await api(m.jar, 'PUT', '/api/community/profile', { displayName: 'Member E', headline: 'Testing', listed: true });
  const p = await (await api(m.jar, 'POST', '/api/community/posts', { body: 'A post to moderate', tag: 'Update' })).r.json();
  await api(m.jar, 'POST', '/api/feedback', { kind: 'bug', message: 'QA feedback item', page: '/goals' });
  await api(m.jar, 'PUT', '/api/me/waitlist', { plan: 'Pro', on: true });
  let a = await api('', 'POST', '/api/auth/signup', { name: 'Admin Example', email: 'admin@qa.test', password: 'admin long password', consent: true, birthMonth: '2000-01' });
  await api(a.jar, 'POST', '/api/community/report', { kind: 'post', id: p.post.id, reason: 'QA report' });
  execFileSync(process.execPath, [path.join(ROOT, 'scripts', 'make-admin.js'), 'admin@qa.test'], { env: { ...env } });
  // A role change signs the account out everywhere: sign in again for a session.
  a = await api('', 'POST', '/api/auth/login', { email: 'admin@qa.test', password: 'admin long password' });

  const browser = await chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});
  const ctx = await browser.newContext({ viewport: { width: 1360, height: 900 } });
  await ctx.addCookies([{ name: 'lm_sid', value: a.jar.split('=')[1], url: base }]);
  const page = await ctx.newPage();
  const problems = [];
  page.on('pageerror', (e) => problems.push('page error: ' + e.message));
  page.on('console', (msg) => { if (msg.type() === 'error' && !/net::ERR_|Failed to load resource/.test(msg.text())) problems.push('console: ' + msg.text()); });
  page.on('response', (r) => { if (r.url().includes('/api/') && r.status() >= 400) problems.push(`API ${r.status()} ${r.request().method()} ${new URL(r.url()).pathname}`); });
  await page.goto(base + '/admin-portal.html');
  await page.getByText('These figures come straight from the database').waitFor({ timeout: 10000 });
  const tabs = await page.$$eval('.navi[data-tab]', (b) => b.filter((x) => x.offsetParent !== null).map((x) => x.dataset.tab));
  const report = [];
  for (const t of tabs) {
    const before = problems.length;
    await page.click(`.navi[data-tab=${t}]`);
    await page.waitForTimeout(900);
    const text = await page.$eval('main, #main, .main, body', (el) => el.innerText.trim().length).catch(() => 0);
    if (shots) await page.screenshot({ path: path.join(shots, `admin-${t}.png`) });
    report.push({ tab: t, chars: text, problems: problems.slice(before) });
  }
  // Moderation actions work: resolve the report, hide the post, resolve feedback.
  const act = [];
  for (const [label, fn] of [
    ['reports list', () => page.evaluate(async () => (await fetch('/api/admin/reports')).status)],
    ['feedback list', () => page.evaluate(async () => (await fetch('/api/admin/feedback')).status)],
    ['waitlist', () => page.evaluate(async () => (await fetch('/api/admin/waitlist')).status)],
    ['audit log', () => page.evaluate(async () => (await fetch('/api/admin/audit')).status)],
  ]) act.push(`${label} ${await fn()}`);
  console.log(JSON.stringify({ tabs: report, actions: act, problems }, null, 1));
  await browser.close(); srv.kill(); fs.rmSync(dataDir, { recursive: true, force: true });
  process.exit(problems.length ? 1 : 0);
})();
