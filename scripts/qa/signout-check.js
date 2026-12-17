#!/usr/bin/env node
'use strict';
// Shared-device safety in a real browser (review F01, F02, F25, F26):
//  - log out while the network drops the request: the screen locks, stays
//    locked after a reload, and unlocks only once the server confirms;
//  - a second tab locks as soon as the first one signs out;
//  - with Arabic selected, nothing goes to an online translation service;
//  - "Skip to content" keeps the current page and focuses the main area;
//  - the save status is visible on a phone.
// In-process server, temporary database, made-up account.
//   CHROMIUM_PATH=/path/to/chrome node scripts/qa/signout-check.js
const http = require('node:http'); const fs = require('node:fs'); const os = require('node:os'); const path = require('node:path');
const { chromium } = require('playwright');
const { createApp } = require('../../server/app');
const ROOT = path.resolve(__dirname, '..', '..');
(async () => {
  const dataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'lumera-signout-'));
  const h = createApp({ NODE_ENV: 'development', isProd: false, APP_ENV: 'staging', DATA_DIR: dataDir, PUBLIC_DIR: path.join(ROOT, 'public'),
    PUBLIC_URL: 'http://placeholder', DATA_ENCRYPTION_KEY: '55'.repeat(32), SESSION_TTL_DAYS: 30, COOKIE_SECURE: false, TRUST_PROXY: false,
    ADMIN_EMAILS: [], LOGO_LOOKUPS: false, RESEND_API_KEY: '', MAIL_FROM: '', SUPPORT_EMAIL: '',
    SITE_PASSWORD: '', NOINDEX: true, FEEDBACK_ENABLED: false, SERVE_PREVIEWS: false, LOG_REQUESTS: false },
  { fetchImpl: async () => ({ ok: false, status: 404, headers: { get: () => '' }, json: async () => ({}) }), log: { warn() {}, error() {}, log() {} } });
  const srv = http.createServer(h); await new Promise((r) => srv.listen(0, '127.0.0.1', r));
  const base = `http://127.0.0.1:${srv.address().port}`;
  const browser = await chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});
  const ok = (cond, msg) => { if (!cond) { console.error('FAIL ' + msg); process.exitCode = 1; } else console.log('ok   ' + msg); };
  const errs = []; const external = [];
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  ctx.on('request', (r) => { if (/translate\.googleapis|mymemory/.test(r.url())) external.push(r.url()); });
  const page = await ctx.newPage(); page.on('pageerror', (e) => errs.push(e.message));
  await page.goto(base + '/app.html#/login'); await page.waitForTimeout(1200);
  await page.evaluate(() => { localStorage.setItem('lumera_guide_tut_done', '1'); localStorage.setItem('lumera_guide_lumera', '1'); });
  const api = (method, url, body) => page.evaluate(async ([m, u, b]) => {
    const r = await fetch(u, { method: m, headers: { 'X-Lumera': '1', 'Content-Type': 'application/json' }, body: b ? JSON.stringify(b) : undefined });
    return { status: r.status, data: await r.json().catch(() => null) }; }, [method, url, body]);
  const su = await api('POST', '/api/auth/signup', { name: 'Sam Example', email: 'sam@signout.test', password: 'a long and fine password', consent: true, birthMonth: '2002-05' });
  ok(su.status === 201, 'made-up account created');
  await api('PUT', '/api/me/state', { state: { onboarded: true, lastUpdated: Date.now(), lastPrompt: Date.now(), profile: { name: 'Sam', region: 'UK', currency: 'GBP' }, expenses: { incomeNet: 2000, rent: 700 }, lang: 'ar' } });
  await page.goto(base + '/app.html#/budget'); await page.waitForTimeout(2500);
  ok(external.length === 0, 'Arabic selected: no request to an online translation service');
  await page.evaluate(() => { localStorage.setItem('lumera_mt_ar', '{"I cannot pay rent":"x"}'); });
  await page.reload(); await page.waitForTimeout(2000);
  ok(await page.evaluate(() => !Object.keys(localStorage).some((k) => k.startsWith('lumera_mt_'))), 'old translation caches are deleted on load');
  await page.evaluate(() => { const L = (window.LANGS || []); }); // keep the page warm
  await api('PUT', '/api/me/state', { state: { onboarded: true, lastUpdated: Date.now(), lastPrompt: Date.now(), profile: { name: 'Sam', region: 'UK', currency: 'GBP' }, expenses: { incomeNet: 2000, rent: 700 }, lang: 'en' } });
  await page.goto(base + '/app.html#/budget'); await page.waitForTimeout(2200);
  // F26: skip link keeps the route and focuses main.
  await page.keyboard.press('Tab'); await page.keyboard.press('Enter'); await page.waitForTimeout(300);
  const sk = await page.evaluate(() => ({ hash: location.hash, active: document.activeElement && document.activeElement.id }));
  ok(sk.hash === '#/budget' && sk.active === 'main', `skip link keeps #/budget and focuses main (${JSON.stringify(sk)})`);
  ok(await page.locator('[role=status].lg-pill').first().isVisible(), 'save status is visible on a phone');
  // Second tab on the same account.
  const tab2 = await ctx.newPage(); tab2.on('pageerror', (e) => errs.push(e.message));
  await tab2.goto(base + '/app.html#/budget'); await tab2.waitForTimeout(2200);
  // F02: logout request lost.
  await ctx.route('**/api/auth/logout', (r) => r.abort());
  await page.goto(base + '/app.html#/settings'); await page.waitForTimeout(1500);
  if (process.env.SHOT) await page.screenshot({ path: process.env.SHOT });
  // By role in the page, not by text: the interface may be translated.
  await page.locator('button.justify-start.text-berry').last().click(); await page.waitForTimeout(300);
  await page.locator('div.fixed.inset-0 button.text-berry').last().click();
  await page.getByText('couldn’t confirm you’re signed out').waitFor({ timeout: 10000 });
  ok(true, 'lost logout request: the screen says sign-out is not confirmed and stays locked');
  await tab2.waitForTimeout(800);
  ok(await tab2.locator('[role=alertdialog]').count() > 0, 'the other tab locks too');
  await page.reload(); await page.waitForTimeout(6000);
  ok(await page.locator('[role=alertdialog]').count() > 0, 'after a reload the device is still locked');
  ok(!(await page.locator('main#main').count()), 'no private screen shows while locked');
  await ctx.unroute('**/api/auth/logout');
  await page.locator('button:has-text("Try again")').click(); await page.waitForTimeout(2500);
  const s2 = await api('GET', '/api/auth/session');
  ok(!s2.data || !s2.data.user, 'after retry the server session is gone');
  ok(await page.locator('[role=alertdialog]').count() === 0, 'and the lock lifts');
  ok(!errs.length, 'no page errors ' + errs.join('; '));
  await browser.close(); srv.close(); h.close(); fs.rmSync(dataDir, { recursive: true, force: true });
})().catch((e) => { console.error(e); process.exit(1); });
