#!/usr/bin/env node
'use strict';
// "Ready for 1,000 users": a throwaway local server, N simulated members each
// signing up, saving figures, reading the community feed and their state, run
// with a fixed number in flight at once. Prints latency percentiles and errors.
//   node scripts/qa/load-test.js [members=1000] [concurrency=50]
const { spawn } = require('node:child_process');
const fs = require('node:fs'); const os = require('node:os'); const path = require('node:path'); const net = require('node:net');
const ROOT = path.resolve(__dirname, '..', '..');
const N = Number(process.argv[2] || 1000), C = Number(process.argv[3] || 50);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const freePort = () => new Promise((r) => { const s = net.createServer(); s.listen(0, () => { const p = s.address().port; s.close(() => r(p)); }); });
const pct = (a, p) => a.length ? a[Math.min(a.length - 1, Math.floor(a.length * p))] : 0;
(async () => {
  const port = await freePort(); const base = `http://127.0.0.1:${port}`;
  const dataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'lumera-load-'));
  // Never inherit real credentials: outbound services stay off.
  const clean = Object.fromEntries(Object.entries(process.env).filter(([k]) => !/^(RESEND_|B2_|LOGO_DEV|BRANDFETCH|MAIL_FROM|SITE_PASSWORD|DATA_ENCRYPTION_KEY|ADMIN_)/.test(k)));
  const srv = spawn(process.execPath, ['server/index.js'], { cwd: ROOT, stdio: 'ignore', env: { ...clean, RESEND_API_KEY: '', BACKUP_EVERY_HOURS: '0', PORT: String(port), HOST: '127.0.0.1',
    NODE_ENV: 'production', APP_ENV: 'staging', DATA_DIR: dataDir, DATA_ENCRYPTION_KEY: '55'.repeat(32), TRUST_PROXY: 'true', COOKIE_SECURE: 'false', LOG_REQUESTS: 'false', LOGO_LOOKUPS: 'false' } });
  for (let i = 0; i < 60; i++) { try { if ((await fetch(base + '/api/health')).ok) break; } catch (e) { /* */ } await sleep(100); }
  const lat = {}; const errors = {};
  const call = async (name, ip, jar, method, url, body) => {
    const t = performance.now();
    try {
      const r = await fetch(base + url, { method, headers: { 'X-Lumera': '1', 'Content-Type': 'application/json', 'X-Forwarded-For': ip, Cookie: jar }, body: body && JSON.stringify(body) });
      await r.arrayBuffer();
      (lat[name] = lat[name] || []).push(performance.now() - t);
      if (r.status >= 400) errors[`${name} ${r.status}`] = (errors[`${name} ${r.status}`] || 0) + 1;
      return (r.headers.get('set-cookie') || '').split(';')[0] || jar;
    } catch (e) { errors[`${name} ${e.code || e.message}`] = (errors[`${name} ${e.code || e.message}`] || 0) + 1; return jar; }
  };
  const one = async (i) => {
    const ip = `10.${(i >> 16) & 255}.${(i >> 8) & 255}.${i & 255}`;
    let jar = await call('signup', ip, '', 'POST', '/api/auth/signup', { name: 'Load ' + i, email: `load${i}@load.test`, password: 'load test password ' + i, consent: true, birthMonth: '2000-01' });
    await call('save-state', ip, jar, 'PUT', '/api/me/state', { state: { onboarded: true, profile: { income: 2000 + i }, expenses: { rent: 700, food: 250, fun: 120 }, goals: [{ name: 'Laptop', target: 900, saved: i % 900 }] } });
    // Each account must get back its own figures, not someone else's.
    const t = performance.now();
    const rs = await fetch(base + '/api/me/state', { headers: { 'X-Lumera': '1', 'X-Forwarded-For': ip, Cookie: jar } }).then((r) => r.json()).catch(() => null);
    (lat['read-state'] = lat['read-state'] || []).push(performance.now() - t);
    if (!rs || !rs.state || rs.state.profile.income !== 2000 + i) errors['read-state wrong data'] = (errors['read-state wrong data'] || 0) + 1;
    await call('feed', ip, jar, 'GET', '/api/community/feed');
    await call('home-page', ip, jar, 'GET', '/');
    jar = await call('login', ip, jar, 'POST', '/api/auth/login', { email: `load${i}@load.test`, password: 'load test password ' + i });
  };
  const t0 = performance.now(); let next = 0;
  await Promise.all(Array.from({ length: C }, async () => { while (next < N) await one(next++); }));
  const secs = (performance.now() - t0) / 1000;
  const total = Object.values(lat).reduce((s, a) => s + a.length, 0);
  console.log(`${N} members, ${C} at once, ${total} requests in ${secs.toFixed(1)} s (${(total / secs).toFixed(0)} req/s)`);
  for (const [k, a] of Object.entries(lat)) { a.sort((x, y) => x - y); console.log(`${k.padEnd(11)} p50 ${pct(a, .5).toFixed(0).padStart(5)} ms  p95 ${pct(a, .95).toFixed(0).padStart(5)} ms  p99 ${pct(a, .99).toFixed(0).padStart(5)} ms`); }
  console.log('errors', JSON.stringify(errors));
  console.log('database size', (fs.statSync(path.join(dataDir, 'lumera.db')).size / 1024 / 1024).toFixed(1), 'MB; server memory not sampled');
  srv.kill(); fs.rmSync(dataDir, { recursive: true, force: true });
  if (Object.keys(errors).length) { console.error('FAIL: errors during the load test'); process.exitCode = 1; }
})();
