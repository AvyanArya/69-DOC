'use strict';
// Regression tests for the launch-candidate security fixes. Each test names
// the finding it guards (see docs/launch/SECURITY-AUDIT.md).
// Run: npm test
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const net = require('node:net');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const { createApp } = require('../app');
const { setRole } = require('../db');

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'lumera-launch-'));
const config = {
  NODE_ENV: 'production', isProd: true, APP_ENV: 'staging', PORT: 0, HOST: '127.0.0.1',
  PUBLIC_DIR: path.join(tmp, 'public'), DATA_DIR: tmp, PUBLIC_URL: 'https://staging.lumera.test',
  DATA_ENCRYPTION_KEY: '33'.repeat(32), SESSION_TTL_DAYS: 30, COOKIE_SECURE: true, TRUST_PROXY: true,
  ADMIN_EMAILS: ['founder@example.com'],
  LOGO_DEV_SECRET_KEY: '', LOGO_DEV_PUBLISHABLE_KEY: '', BRANDFETCH_CLIENT_ID: '', LOGO_LOOKUPS: false,
  RESEND_API_KEY: '', MAIL_FROM: '', SUPPORT_EMAIL: '', SITE_PASSWORD: '', NOINDEX: true,
  FEEDBACK_ENABLED: true, SERVE_PREVIEWS: false, LOG_REQUESTS: false,
};
fs.mkdirSync(config.PUBLIC_DIR, { recursive: true });
fs.writeFileSync(path.join(config.PUBLIC_DIR, 'index.html'), '<!doctype html><title>Lumera</title>');

const quiet = { warn() {}, error() {}, log() {} };
let server, base, handler;
before(async () => {
  handler = createApp(config, { fetchImpl: async () => ({ ok: false, status: 404 }), log: quiet });
  server = http.createServer(handler);
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  base = `http://127.0.0.1:${server.address().port}`;
});
after(() => { server.close(); handler.close(); fs.rmSync(tmp, { recursive: true, force: true }); });

let ipSeq = 10;
function client(ip = `198.51.100.${ipSeq++}`) {
  let jar = '';
  return async (method, url, body) => {
    const headers = { 'X-Lumera': '1', 'X-Forwarded-For': ip };
    if (jar) headers.Cookie = jar;
    if (body !== undefined) headers['Content-Type'] = 'application/json';
    const r = await fetch(base + url, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
    const set = r.headers.get('set-cookie');
    if (set) jar = set.split(';')[0].endsWith('=') ? '' : set.split(';')[0];
    const data = (r.headers.get('content-type') || '').includes('json') ? await r.json() : await r.text();
    return { status: r.status, data };
  };
}
const PW = 'a fine long password';

test('F-01 admin takeover: a listed email gets no admin role on sign-up or log-in', async () => {
  const c = client();
  let r = await c('POST', '/api/auth/signup', { name: 'Imposter', email: 'founder@example.com', password: PW, consent: true });
  assert.equal(r.status, 201);
  assert.equal(r.data.user.role, 'user');
  assert.equal((await c('GET', '/api/admin/overview')).status, 403);
  r = await c('POST', '/api/auth/login', { email: 'FOUNDER@example.com', password: PW });
  assert.equal(r.data.user.isAdmin, false, 'logging in again does not promote either');
  assert.equal((await c('GET', '/api/admin/overview')).status, 403);
});

test('F-01 admin is granted and revoked only from the server (make-admin)', async () => {
  const c = client();
  await c('POST', '/api/auth/signup', { name: 'Real Admin', email: 'real@example.com', password: PW, consent: true });
  assert.equal(setRole(handler.db, 'nobody@example.com', 'admin'), null);
  setRole(handler.db, 'real@example.com', 'admin');
  assert.equal((await c('GET', '/api/admin/overview')).status, 200);
  setRole(handler.db, 'real@example.com', 'user');
  assert.equal((await c('GET', '/api/auth/me')).status, 401, 'revoking signs the person out');
  // There is no HTTP way to become admin: mass assignment is ignored.
  const m = client();
  const r = await m('POST', '/api/auth/signup', { name: 'Mass', email: 'mass@example.com', password: PW, consent: true, role: 'admin', isAdmin: true });
  assert.equal(r.data.user.role, 'user');
});

test('F-01 the make-admin script works against a data directory', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'lumera-cli-'));
  const env = { ...process.env, DATA_DIR: dir, NODE_ENV: 'development', APP_ENV: 'development' };
  const script = path.join(__dirname, '..', '..', 'scripts', 'make-admin.js');
  const { open } = require('../db');
  const db = open(path.join(dir, 'lumera.db'));
  db.prepare("INSERT INTO users (email, name, password_hash, created_at) VALUES ('cli@example.com', 'Cli', 'x', 1)").run();
  db.close();
  assert.match(execFileSync(process.execPath, [script, 'cli@example.com'], { env }).toString(), /now an admin/);
  assert.throws(() => execFileSync(process.execPath, [script, 'missing@example.com'], { env, stdio: 'pipe' }));
  const db2 = open(path.join(dir, 'lumera.db'));
  assert.equal(db2.prepare("SELECT role FROM users WHERE email = 'cli@example.com'").get().role, 'admin');
  db2.close();
  fs.rmSync(dir, { recursive: true, force: true });
});

test('F-02 deleting an account removes the feedback (and contact) it sent; export includes it', async () => {
  const c = client();
  await c('POST', '/api/auth/signup', { name: 'Leaver', email: 'leaver@example.com', password: PW, consent: true });
  await c('POST', '/api/feedback', { kind: 'idea', message: 'Please add dark mode', contact: 'leaver.personal@example.com' });
  const ex = await c('GET', '/api/me/export');
  assert.equal(ex.data.feedback.length, 1);
  assert.equal(ex.data.feedback[0].contact, 'leaver.personal@example.com');
  assert.equal((await c('DELETE', '/api/me', { password: PW })).status, 200);
  const left = handler.db.prepare("SELECT COUNT(*) AS n FROM feedback WHERE contact = 'leaver.personal@example.com' OR message = 'Please add dark mode'").get();
  assert.equal(left.n, 0);
});

test('F-03 sign-up enumeration: the "already exists" answer is throttled per network', async () => {
  const c = client();
  await c('POST', '/api/auth/signup', { name: 'Known', email: 'known@example.com', password: PW, consent: true });
  const probe = client();
  const codes = [];
  for (let i = 0; i < 7; i++) codes.push((await probe('POST', '/api/auth/signup', { name: 'P', email: 'known@example.com', password: PW, consent: true })).status);
  assert.deepEqual(codes.slice(0, 5), [409, 409, 409, 409, 409]);
  assert.deepEqual(codes.slice(5), [429, 429]);
});

test('F-04 an oversized body gets a clean 413, not a reset connection', async () => {
  const big = JSON.stringify({ kind: 'bug', message: 'x'.repeat(200 * 1024) });
  const r = await fetch(base + '/api/feedback', { method: 'POST', headers: { 'X-Lumera': '1', 'Content-Type': 'application/json' }, body: big });
  assert.equal(r.status, 413);
  assert.match((await r.json()).error, /too large/);
  // Without a Content-Length (chunked), the limit still answers 413.
  const port = server.address().port;
  const status = await new Promise((resolve, reject) => {
    const s = net.connect(port, '127.0.0.1', () => {
      s.write('POST /api/feedback HTTP/1.1\r\nHost: x\r\nX-Lumera: 1\r\nContent-Type: application/json\r\nTransfer-Encoding: chunked\r\n\r\n');
      const chunk = 'y'.repeat(32 * 1024);
      for (let i = 0; i < 8; i++) s.write(chunk.length.toString(16) + '\r\n' + chunk + '\r\n');
      s.write('0\r\n\r\n');
    });
    let buf = '';
    s.on('data', (d) => { buf += d; });
    s.on('end', () => resolve(Number((buf.match(/^HTTP\/1\.1 (\d+)/) || [])[1])));
    s.on('error', reject);
  });
  assert.equal(status, 413);
});

test('F-05 password hashing no longer blocks other requests', async () => {
  const c = client();
  await c('POST', '/api/auth/signup', { name: 'Fast', email: 'fast@example.com', password: PW, consent: true });
  const logins = Array.from({ length: 8 }, (_, i) => client(`192.0.2.${i + 1}`)('POST', '/api/auth/login', { email: 'fast@example.com', password: PW }));
  const t = Date.now();
  const health = await fetch(base + '/api/health');
  const waited = Date.now() - t;
  assert.equal(health.status, 200);
  const results = await Promise.all(logins);
  assert.ok(results.every((r) => r.status === 200));
  assert.ok(waited < 150, `health check waited ${waited} ms behind password hashing`);
});
