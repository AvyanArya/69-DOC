#!/usr/bin/env node
'use strict';
// Responsive sweep: every website page, every app screen (demo account) and
// every admin-portal tab, at phone, split-screen, tablet, laptop and wide
// sizes. Flags sideways overflow and visible elements that spill off-screen.
//   CHROMIUM_PATH=/path/to/chrome node scripts/qa/responsive.js [shots-dir] [--only=app|site|admin] [--sizes=phone,laptop]
const { spawn, execFileSync } = require('node:child_process');
const fs = require('node:fs'); const os = require('node:os'); const path = require('node:path'); const net = require('node:net');
const { chromium } = require('playwright');
const ROOT = path.resolve(__dirname, '..', '..');
const shots = process.argv[2] && !process.argv[2].startsWith('--') ? process.argv[2] : '';
const only = (process.argv.find((a) => a.startsWith('--only=')) || '').slice(7);
const pick = (process.argv.find((a) => a.startsWith('--sizes=')) || '').slice(8).split(',').filter(Boolean);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const freePort = () => new Promise((r) => { const s = net.createServer(); s.listen(0, () => { const p = s.address().port; s.close(() => r(p)); }); });

// width x height, and whether it is a touch device
const SIZES = [
  ['phone-small', 320, 640, true], ['phone', 390, 844, true], ['phone-large', 430, 932, true],
  ['split-phone', 500, 900, false],        // half of a small laptop screen
  ['tablet-portrait', 768, 1024, true], ['ipad-air', 820, 1180, true],
  ['split-laptop', 720, 900, false],       // half of a 1440 screen
  ['tablet-landscape', 1024, 768, true], ['laptop-short', 1280, 600, false], ['laptop', 1366, 768, false],
  ['desktop', 1440, 900, false], ['wide', 1920, 1080, false], ['ultrawide', 2560, 1080, false],
];
const SITE = ['/', '/worlds.html', '/leaf.html', '/atlas.html', '/shield.html', '/forge.html', '/features.html', '/how-it-works.html',
  '/about.html', '/team.html', '/pricing.html', '/privacy.html', '/terms.html', '/cookies.html', '/refunds.html'];
const APP = ['/dashboard', '/review', '/benchmarks', '/recommendations', '/budget', '/goals', '/emergency', '/subscriptions', '/networth',
  '/simulator', '/twin', '/assistant', '/chats', '/community', '/badges', '/settings', '/hub', '/learn', '/quiz', '/habits', '/challenges',
  '/glossary', '/invest', '/market', '/news', '/globe', '/exchanges', '/credit', '/debt', '/insurance', '/retirement', '/careers',
  '/firms', '/universities', '/tests', '/salary', '/subjects', '/prep', '/cv', '/opportunities', '/sideincome', '/finance-vs-econ',
  '/career-lab', '/updates', '/pricing', '/privacy', '/about', '/team', '/resources', '/analytics', '/world', '/login', '/signup'];

// Visible elements whose box leaves the viewport sideways, unless a parent
// clips or scrolls them on purpose (carousels, marquees, scroll rows).
const AUDIT = () => {
  const W = document.documentElement.clientWidth;
  const out = [];
  const clipped = (el) => { for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
    const s = getComputedStyle(p); if (/(auto|scroll|hidden|clip)/.test(s.overflowX) || /(hidden|clip)/.test(s.overflow)) return true; } return false; };
  for (const el of document.querySelectorAll('body *')) {
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) continue;
    const s = getComputedStyle(el);
    if (s.visibility === 'hidden' || s.position === 'fixed' && r.right <= 0) continue;
    if ((r.right > W + 2 || r.left < -2) && !clipped(el)) {
      if (el.closest('[aria-hidden="true"]') || /atmo|grain|wash|glow|blob|aurora/.test(el.className && el.className.baseVal === undefined ? el.className : '')) continue;
      const name = el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (typeof el.className === 'string' && el.className ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.') : '');
      out.push(`${name} [${Math.round(r.left)}..${Math.round(r.right)}]`);
    }
  }
  return { sideScroll: document.documentElement.scrollWidth > W + 1, scrollWidth: document.documentElement.scrollWidth, W, offenders: [...new Set(out)].slice(0, 4) };
};

(async () => {
  const port = await freePort(); const base = `http://127.0.0.1:${port}`;
  const dataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'lumera-resp-'));
  const env = { ...process.env, PORT: String(port), HOST: '127.0.0.1', APP_ENV: 'staging', NODE_ENV: 'development', DATA_DIR: dataDir,
    PUBLIC_DIR: path.join(ROOT, 'public'), LOGO_LOOKUPS: 'false', FEEDBACK_ENABLED: 'true' };
  const srv = spawn(process.execPath, ['server/index.js'], { cwd: ROOT, env, stdio: 'ignore' });
  for (let i = 0; i < 60; i++) { try { if ((await fetch(base + '/api/health')).ok) break; } catch (e) { /* */ } await sleep(100); }
  const r = await fetch(base + '/api/auth/signup', { method: 'POST', headers: { 'X-Lumera': '1', 'Content-Type': 'application/json' },
    body: JSON.stringify({ name: 'Admin Example', email: 'admin@resp.test', password: 'admin long password', consent: true, birthMonth: '2000-01' }) });
  let adminCookie = (r.headers.get('set-cookie') || '').split(';')[0].split('=')[1];
  execFileSync(process.execPath, [path.join(ROOT, 'scripts', 'make-admin.js'), 'admin@resp.test'], { env });
  // The role change signed the account out: sign in again for the admin cookie.
  const r2 = await fetch(base + '/api/auth/login', { method: 'POST', headers: { 'X-Lumera': '1', 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: 'admin@resp.test', password: 'admin long password' }) });
  adminCookie = (r2.headers.get('set-cookie') || '').split(';')[0].split('=')[1];

  const browser = await chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});
  const problems = []; let checked = 0;
  const note = (where, size, a) => { checked++; if (a.sideScroll || a.offenders.length) problems.push({ where, size, ...a }); };
  for (const [label, w, h, touch] of SIZES.filter(([l]) => !pick.length || pick.includes(l))) {
    const ctx = await browser.newContext({ viewport: { width: w, height: h }, hasTouch: touch, isMobile: touch && w < 600, reducedMotion: 'reduce' });
    await ctx.addCookies([{ name: 'lm_sid', value: adminCookie, url: base }]);
    const page = await ctx.newPage();
    const errs = []; page.on('pageerror', (e) => errs.push(e.message));
    if (!only || only === 'site') for (const u of SITE) {
      await page.goto(base + u, { waitUntil: 'domcontentloaded' }); await page.waitForTimeout(500);
      await page.evaluate(async () => { for (let y = 0; y < document.body.scrollHeight; y += 700) { scrollTo(0, y); await new Promise((r) => setTimeout(r, 15)); } scrollTo(0, 0); });
      note('site ' + u, label, await page.evaluate(AUDIT));
      if (shots && ['/', '/features.html', '/team.html', '/pricing.html'].includes(u)) await page.screenshot({ path: path.join(shots, `site-${u.replace(/\W/g, '') || 'home'}-${label}.png`) });
    }
    if (!only || only === 'app') {
      // The demo account, in its own context: the admin cookie would open a
      // real (empty) account and every screen would be the questionnaire.
      const actx = await browser.newContext({ viewport: { width: w, height: h }, hasTouch: touch, isMobile: touch && w < 600, reducedMotion: 'reduce' });
      const ap = await actx.newPage(); ap.on('pageerror', (e) => errs.push(e.message));
      await ap.goto(base + '/app.html?preview=demo#/dashboard'); await ap.waitForTimeout(2500);
      for (const sel of ['button:has-text("Skip the tour")', '[aria-label="Dismiss"]']) { const b = ap.locator(sel).first(); if (await b.count()) await b.click().catch(() => {}); }
      for (const u of APP) {
        await ap.evaluate((u) => { location.hash = '#' + u; }, u); await ap.waitForTimeout(650);
        note('app ' + u, label, await ap.evaluate(AUDIT));
        if (shots && ['/dashboard', '/budget', '/community', '/market', '/goals', '/twin'].includes(u)) await ap.screenshot({ path: path.join(shots, `app-${u.slice(1)}-${label}.png`) });
      }
      await actx.close();
    }
    if (!only || only === 'admin') {
      await page.goto(base + '/admin-portal.html'); await page.waitForTimeout(1800);
      const tabs = await page.$$eval('.navi[data-tab]', (b) => b.filter((x) => getComputedStyle(x).display !== 'none' && !x.closest('[hidden]')).map((x) => x.dataset.tab));
      for (const t of tabs) {
        await page.evaluate((t) => { const b = document.querySelector(`.navi[data-tab=${t}]`); if (b) b.click(); }, t); await page.waitForTimeout(500);
        note('admin ' + t, label, await page.evaluate(AUDIT));
        if (shots && ['overview', 'users'].includes(t)) await page.screenshot({ path: path.join(shots, `admin-${t}-${label}.png`) });
      }
    }
    if (errs.length) problems.push({ where: 'page errors', size: label, offenders: errs.slice(0, 3) });
    await ctx.close();
  }
  await browser.close(); srv.kill(); fs.rmSync(dataDir, { recursive: true, force: true });
  console.log(JSON.stringify({ checked, problems }, null, 1));
  process.exit(problems.length ? 1 : 0);
})();
