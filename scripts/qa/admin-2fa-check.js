#!/usr/bin/env node
'use strict';
// Two-step sign-in for admins, in a real browser, with REQUIRE_ADMIN_2FA on:
// sign in -> setup screen -> code from the key -> portal opens -> sign out ->
// sign-in now asks for a code. Throwaway server and made-up account.
//   CHROMIUM_PATH=/path/to/chrome node scripts/qa/admin-2fa-check.js [shots-dir]
const { spawn, execFileSync } = require('node:child_process');
const fs = require('node:fs'); const os = require('node:os'); const path = require('node:path'); const net = require('node:net');
const { chromium } = require('playwright');
const totp = require('../../server/totp');
const ROOT = path.resolve(__dirname, '..', '..');
const shots = process.argv[2];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const freePort = () => new Promise((r) => { const s = net.createServer(); s.listen(0, () => { const p = s.address().port; s.close(() => r(p)); }); });
(async () => {
  const port = await freePort(); const base = `http://127.0.0.1:${port}`;
  const dataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'lumera-2fa-'));
  const env = { ...process.env, PORT: String(port), HOST: '127.0.0.1', APP_ENV: 'staging', NODE_ENV: 'development', DATA_DIR: dataDir,
    PUBLIC_DIR: path.join(ROOT, 'public'), REQUIRE_ADMIN_2FA: 'true', LOGO_LOOKUPS: 'false' };
  const srv = spawn(process.execPath, ['server/index.js'], { cwd: ROOT, env, stdio: 'ignore' });
  for (let i = 0; i < 60; i++) { try { if ((await fetch(base + '/api/health')).ok) break; } catch (e) { /* */ } await sleep(100); }
  await fetch(base + '/api/auth/signup', { method: 'POST', headers: { 'X-Lumera': '1', 'Content-Type': 'application/json' },
    body: JSON.stringify({ name: 'Admin Example', email: 'admin@2fa.test', password: 'admin long password', consent: true, birthMonth: '1999-05' }) });
  execFileSync(process.execPath, [path.join(ROOT, 'scripts', 'make-admin.js'), 'admin@2fa.test'], { env });
  const browser = await chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});
  const page = await browser.newPage({ viewport: { width: 1280, height: 860 } });
  const errs = []; page.on('pageerror', (e) => errs.push(e.message));
  const ok = (cond, msg) => { if (!cond) { console.error('FAIL ' + msg); process.exitCode = 1; } else console.log('ok   ' + msg); };
  ok((await page.goto(base + '/admin-portal.html')).status() === 404, 'the portal page is not served to someone signed out');
  const appLogin = async (code) => {
    await page.goto(base + '/app.html#/login'); await page.locator('#loader').waitFor({ state: 'detached' }).catch(() => {});
    await page.fill('input[name=email]', 'admin@2fa.test'); await page.fill('input[name=password]', 'admin long password');
    await page.locator('form button[type=submit]').click();
    if (code) {
      await page.locator('input[name=one-time-code]').waitFor({ timeout: 8000 });
      await page.fill('input[name=one-time-code]', code); await page.locator('form button[type=submit]').click();
    }
    await page.waitForFunction(() => !location.hash.startsWith('#/login'), null, { timeout: 8000 });
  };
  await appLogin();
  await page.goto(base + '/admin-portal.html'); await page.waitForTimeout(1500);
  await page.locator('#gate2fa').waitFor({ state: 'visible', timeout: 8000 });
  const secret = (await page.textContent('#g2Secret')).replace(/\s/g, '');
  ok(/^[A-Z2-7]{32}$/.test(secret), 'setup screen shows a base32 key');
  if (shots) await page.screenshot({ path: path.join(shots, 'admin-2fa-setup.png') });
  await page.fill('#g2Code', '000000'); await page.click('#g2Btn'); await page.waitForTimeout(500);
  ok((await page.textContent('#g2Err')).length > 0, 'a wrong code is refused with a message');
  await page.fill('#g2Code', totp.codeFor(secret, totp.stepAt())); await page.click('#g2Btn');
  await page.getByText('These figures come straight from the database').waitFor({ timeout: 8000 });
  ok(true, 'portal opens after two-step sign-in is turned on');
  await page.evaluate(() => fetch('/api/auth/logout', { method: 'POST', headers: { 'X-Lumera': '1' } }));
  await appLogin(totp.codeFor(secret, totp.stepAt() + 1));
  ok(true, 'app sign-in asks for the code and accepts it');
  if (shots) await page.screenshot({ path: path.join(shots, 'admin-2fa-code.png') });
  await page.goto(base + '/admin-portal.html');
  await page.getByText('These figures come straight from the database').waitFor({ timeout: 8000 });
  ok(true, 'the portal opens after signing in with the code');
  ok(!errs.length, 'no page errors ' + errs.join('; '));
  await browser.close(); srv.kill(); fs.rmSync(dataDir, { recursive: true, force: true });
})();
