#!/usr/bin/env node
'use strict';
// Sign-up with email confirmation, in a real browser, with email "on" through
// a stub (nothing is sent anywhere): form -> "check your email" -> link ->
// questionnaire; plus a second sign-up for the same address shows the same
// screen. In-process server, temporary database, made-up accounts.
//   CHROMIUM_PATH=/path/to/chrome node scripts/qa/verify-flow-check.js [shots-dir]
const http = require('node:http'); const fs = require('node:fs'); const os = require('node:os'); const path = require('node:path');
const { chromium } = require('playwright');
const { createApp } = require('../../server/app');
const ROOT = path.resolve(__dirname, '..', '..');
const shots = process.argv[2];
(async () => {
  const mails = [];
  const fetchImpl = async (url, opts = {}) => {
    if (String(url) === 'https://api.resend.com/emails') { mails.push(JSON.parse(opts.body)); return { ok: true, status: 200, json: async () => ({}) }; }
    return { ok: false, status: 404, headers: { get: () => '' }, arrayBuffer: async () => Buffer.alloc(0), json: async () => ({}) };
  };
  const dataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'lumera-verify-'));
  const h = createApp({ NODE_ENV: 'development', isProd: false, APP_ENV: 'staging', DATA_DIR: dataDir, PUBLIC_DIR: path.join(ROOT, 'public'),
    PUBLIC_URL: 'http://placeholder', DATA_ENCRYPTION_KEY: '66'.repeat(32), SESSION_TTL_DAYS: 30, COOKIE_SECURE: false, TRUST_PROXY: false,
    ADMIN_EMAILS: [], LOGO_LOOKUPS: false, RESEND_API_KEY: 're_stub', MAIL_FROM: 'Lumera <hi@lumera.test>', SUPPORT_EMAIL: '',
    SITE_PASSWORD: '', NOINDEX: true, FEEDBACK_ENABLED: false, SERVE_PREVIEWS: false, LOG_REQUESTS: false }, { fetchImpl, log: { warn() {}, error() {}, log() {} } });
  const srv = http.createServer(h); await new Promise((r) => srv.listen(0, '127.0.0.1', r));
  const base = `http://127.0.0.1:${srv.address().port}`;
  const browser = await chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});
  const ok = (cond, msg) => { if (!cond) { console.error('FAIL ' + msg); process.exitCode = 1; } else console.log('ok   ' + msg); };
  const signUp = async (page, email) => {
    await page.goto(base + '/app.html#/signup'); await page.waitForTimeout(1500);
    await page.fill('input[name=name]', 'Vera Example'); await page.fill('input[name=email]', email);
    await page.fill('input[name=new-password]', 'a long and fine password');
    await page.selectOption('select[aria-label="Birth month"]', '04'); await page.selectOption('select[aria-label="Birth year"]', '2003');
    await page.check('input[type=checkbox]'); await page.click('button:has-text("Create account")');
    await page.getByText('Check your email').first().waitFor({ timeout: 8000 });
  };
  const errs = [];
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  const page = await ctx.newPage(); page.on('pageerror', (e) => errs.push(e.message));
  await signUp(page, 'vera@verify.test');
  ok(true, 'sign-up shows "Check your email"');
  if (shots) await page.screenshot({ path: path.join(shots, 'verify-check-email.png') });
  const mail = mails.find((m) => m.to[0] === 'vera@verify.test');
  const token = /verify\?token=([\w-]+)/.exec(mail.text)[1];
  await page.goto(base + '/app.html#/verify?token=' + token);
  await page.waitForFunction(() => location.hash.startsWith('#/onboarding'), null, { timeout: 8000 });
  ok(true, 'the link confirms the email and opens the questionnaire');
  const ctx2 = await browser.newContext({ viewport: { width: 1280, height: 860 } });
  const p2 = await ctx2.newPage(); p2.on('pageerror', (e) => errs.push(e.message));
  await signUp(p2, 'vera@verify.test');
  ok(true, 'signing up again with the same address shows the same screen (no "already exists")');
  ok(mails.some((m) => m.to[0] === 'vera@verify.test' && /already have/.test(m.subject)), 'the owner gets an "already have an account" email');
  await p2.goto(base + '/app.html#/verify?token=' + token); await p2.waitForTimeout(1500);
  ok(await p2.getByText('expired or was already used').count() > 0, 'a used link says so');
  ok(!errs.length, 'no page errors ' + errs.join('; '));
  await browser.close(); srv.close(); h.close(); fs.rmSync(dataDir, { recursive: true, force: true });
})();
