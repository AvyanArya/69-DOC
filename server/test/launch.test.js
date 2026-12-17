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
  let r = await c('POST', '/api/auth/signup', { name: 'Imposter', email: 'founder@example.com', password: PW, consent: true, birthMonth: '2000-01' });
  assert.equal(r.status, 201);
  assert.equal(r.data.user.role, 'user');
  assert.equal((await c('GET', '/api/admin/overview')).status, 403);
  r = await c('POST', '/api/auth/login', { email: 'FOUNDER@example.com', password: PW });
  assert.equal(r.data.user.isAdmin, false, 'logging in again does not promote either');
  assert.equal((await c('GET', '/api/admin/overview')).status, 403);
});

test('F-01 admin is granted and revoked only from the server (make-admin)', async () => {
  const c = client();
  await c('POST', '/api/auth/signup', { name: 'Real Admin', email: 'real@example.com', password: PW, consent: true, birthMonth: '2000-01' });
  assert.equal(setRole(handler.db, 'nobody@example.com', 'admin'), null);
  setRole(handler.db, 'real@example.com', 'admin');
  assert.equal((await c('GET', '/api/admin/overview')).status, 401, 'promotion signs the person out too');
  await c('POST', '/api/auth/login', { email: 'real@example.com', password: PW });
  assert.equal((await c('GET', '/api/admin/overview')).status, 200);
  setRole(handler.db, 'real@example.com', 'user');
  assert.equal((await c('GET', '/api/auth/me')).status, 401, 'revoking signs the person out');
  // There is no HTTP way to become admin: mass assignment is ignored.
  const m = client();
  const r = await m('POST', '/api/auth/signup', { name: 'Mass', email: 'mass@example.com', password: PW, consent: true, birthMonth: '2000-01', role: 'admin', isAdmin: true });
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
  await c('POST', '/api/auth/signup', { name: 'Leaver', email: 'leaver@example.com', password: PW, consent: true, birthMonth: '2000-01' });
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
  await c('POST', '/api/auth/signup', { name: 'Known', email: 'known@example.com', password: PW, consent: true, birthMonth: '2000-01' });
  const probe = client();
  const codes = [];
  for (let i = 0; i < 7; i++) codes.push((await probe('POST', '/api/auth/signup', { name: 'P', email: 'known@example.com', password: PW, consent: true, birthMonth: '2000-01' })).status);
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
  await c('POST', '/api/auth/signup', { name: 'Fast', email: 'fast@example.com', password: PW, consent: true, birthMonth: '2000-01' });
  const logins = Array.from({ length: 8 }, (_, i) => client(`192.0.2.${i + 1}`)('POST', '/api/auth/login', { email: 'fast@example.com', password: PW }));
  const t = Date.now();
  const health = await fetch(base + '/api/health');
  const waited = Date.now() - t;
  assert.equal(health.status, 200);
  const results = await Promise.all(logins);
  assert.ok(results.every((r) => r.status === 200));
  assert.ok(waited < 150, `health check waited ${waited} ms behind password hashing`);
});

// ---- A second server with email on and admin two-step sign-in required ----
const totp = require('../totp');
const { resetTotp } = require('../db');
const mails = [];
const mailFetch = async (url, opts = {}) => {
  if (String(url) === 'https://api.resend.com/emails') { mails.push(JSON.parse(opts.body)); return { ok: true, status: 200, json: async () => ({ id: 'x' }) }; }
  return { ok: false, status: 404 };
};
let srv2, base2, h2;
before(async () => {
  h2 = createApp({ ...config, RESEND_API_KEY: 're_test', MAIL_FROM: 'Lumera <hi@lumera.test>', REQUIRE_ADMIN_2FA: true, MIN_AGE: 16 },
    { fetchImpl: mailFetch, log: quiet, dbFile: ':memory:' });
  srv2 = http.createServer(h2);
  await new Promise((r) => srv2.listen(0, '127.0.0.1', r));
  base2 = `http://127.0.0.1:${srv2.address().port}`;
});
after(() => { srv2.close(); h2.close(); });
function client2(ip = `198.51.100.${ipSeq++}`) {
  let jar = '';
  return async (method, url, body) => {
    const headers = { 'X-Lumera': '1', 'X-Forwarded-For': ip, 'Content-Type': 'application/json' };
    if (jar) headers.Cookie = jar;
    const r = await fetch(base2 + url, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
    const set = r.headers.get('set-cookie');
    if (set) jar = set.split(';')[0].endsWith('=') ? '' : set.split(';')[0];
    return { status: r.status, data: await r.json(), cookie: set };
  };
}
const tokenIn = (to, rx = /verify\?token=([\w-]+)/) => { const m = [...mails].reverse().find((x) => x.to[0] === to && rx.test(x.text)); return m && rx.exec(m.text)[1]; };
async function verified(email, name = 'Member') {
  const c = client2();
  await c('POST', '/api/auth/signup', { name, email, password: PW, consent: true, birthMonth: '2001-06' });
  await c('POST', '/api/auth/verify', { token: tokenIn(email) });
  return c;
}

test('AGE: sign-up needs a birth month and refuses anyone under the minimum age; nothing is kept for them', async () => {
  const c = client2();
  let r = await c('POST', '/api/auth/signup', { name: 'No date', email: 'nodate@example.com', password: PW, consent: true });
  assert.equal(r.status, 400); assert.equal(r.data.code, 'birth');
  const y = new Date().getFullYear() - 15;
  r = await c('POST', '/api/auth/signup', { name: 'Young', email: 'young@example.com', password: PW, consent: true, birthMonth: `${y}-01` });
  assert.equal(r.status, 403); assert.equal(r.data.code, 'age'); assert.match(r.data.error, /16 and over/);
  r = await c('POST', '/api/auth/signup', { name: 'Future', email: 'future@example.com', password: PW, consent: true, birthMonth: '2999-01' });
  assert.equal(r.status, 400);
  assert.equal(h2.db.prepare("SELECT COUNT(*) AS n FROM users WHERE email IN ('young@example.com','nodate@example.com')").get().n, 0);
  r = await c('POST', '/api/auth/signup', { name: 'Old enough', email: 'ok16@example.com', password: PW, consent: true, birthMonth: `${y - 2}-01` });
  assert.equal(r.status, 202);
  const row = h2.db.prepare("SELECT age_checked, consent_at FROM users WHERE email = 'ok16@example.com'").get();
  assert.equal(row.age_checked, 16); assert.ok(row.consent_at > 0);
});

test('VERIFY: with email on, a new account must confirm its address; links work once', async () => {
  const c = client2();
  const r = await c('POST', '/api/auth/signup', { name: 'Vera', email: 'vera@example.com', password: PW, consent: true, birthMonth: '2000-03' });
  assert.equal(r.status, 202); assert.equal(r.data.verify, true); assert.equal(r.cookie, null, 'no session before confirming');
  const l = await client2()('POST', '/api/auth/login', { email: 'vera@example.com', password: PW });
  assert.equal(l.status, 403); assert.equal(l.data.code, 'unverified');
  const token = tokenIn('vera@example.com');
  const v = await c('POST', '/api/auth/verify', { token });
  assert.equal(v.status, 200); assert.equal(v.data.user.email, 'vera@example.com');
  assert.equal((await c('GET', '/api/auth/me')).status, 200);
  assert.equal((await client2()('POST', '/api/auth/verify', { token })).status, 400, 'single use');
  assert.equal((await client2()('POST', '/api/auth/login', { email: 'vera@example.com', password: PW })).status, 200);
});

test('F-03 closed: with email on, sign-up answers the same for new and existing addresses', async () => {
  await verified('taken@example.com', 'Taken');
  const before = mails.length;
  const a = await client2()('POST', '/api/auth/signup', { name: 'Probe', email: 'taken@example.com', password: PW, consent: true, birthMonth: '2000-01' });
  const b = await client2()('POST', '/api/auth/signup', { name: 'Probe', email: 'fresh-probe@example.com', password: PW, consent: true, birthMonth: '2000-01' });
  assert.equal(a.status, 202); assert.equal(b.status, 202);
  assert.deepEqual(Object.keys(a.data).sort(), Object.keys(b.data).sort());
  const toOwner = mails.slice(before).find((m) => m.to[0] === 'taken@example.com');
  assert.match(toOwner.subject, /already have/);
  assert.equal(h2.db.prepare("SELECT name FROM users WHERE email = 'taken@example.com'").get().name, 'Taken', 'existing account untouched');
});

test('2FA: admins must set up two-step sign-in; codes are required, checked and single use', async () => {
  const c = await verified('admin2@example.com', 'Admin Two');
  require('../db').setRole(h2.db, 'admin2@example.com', 'admin');
  await c('POST', '/api/auth/login', { email: 'admin2@example.com', password: PW });
  let r = await c('GET', '/api/admin/overview');
  assert.equal(r.status, 403); assert.equal(r.data.code, 'setup_2fa');
  assert.equal((await client2()('POST', '/api/auth/2fa/setup', {})).status, 401);
  const member = await verified('plain@example.com');
  assert.equal((await member('POST', '/api/auth/2fa/setup', {})).status, 403, 'members cannot');
  const s = await c('POST', '/api/auth/2fa/setup', {});
  assert.match(s.data.uri, /^otpauth:\/\/totp\/Lumera:/);
  const stored = h2.db.prepare("SELECT totp_secret FROM users WHERE email = 'admin2@example.com'").get().totp_secret;
  assert.ok(!Buffer.from(stored).toString('latin1').includes(s.data.secret), 'secret is encrypted at rest');
  assert.equal((await c('POST', '/api/auth/2fa/enable', { code: '000000' })).status, 400);
  const now = totp.codeFor(s.data.secret, totp.stepAt());
  assert.equal((await c('POST', '/api/auth/2fa/enable', { code: now })).status, 200);
  assert.equal((await c('GET', '/api/admin/overview')).status, 200);

  const fresh = client2();
  r = await fresh('POST', '/api/auth/login', { email: 'admin2@example.com', password: PW });
  assert.equal(r.status, 401); assert.equal(r.data.code, 'totp_required'); assert.equal(r.cookie, null);
  r = await fresh('POST', '/api/auth/login', { email: 'admin2@example.com', password: 'wrong password here', code: now });
  assert.equal(r.status, 401); assert.notEqual(r.data.code, 'totp_required', 'a wrong password never reaches the code step');
  r = await fresh('POST', '/api/auth/login', { email: 'admin2@example.com', password: PW, code: '123456' });
  assert.equal(r.data.code, 'totp_invalid');
  r = await fresh('POST', '/api/auth/login', { email: 'admin2@example.com', password: PW, code: now });
  assert.equal(r.data.code, 'totp_invalid', 'the code used to switch it on cannot be replayed');
  const next = totp.codeFor(s.data.secret, totp.stepAt() + 1);
  r = await fresh('POST', '/api/auth/login', { email: 'admin2@example.com', password: PW, code: next });
  assert.equal(r.status, 200); assert.equal(r.data.user.twoFactor, true);
  assert.equal((await fresh('GET', '/api/admin/overview')).status, 200);
  // Lost phone: the server can switch it off.
  resetTotp(h2.db, 'admin2@example.com');
  assert.equal((await fresh('GET', '/api/auth/me')).status, 401);
});

test('TOTP matches the RFC 6238 test vector', () => {
  // RFC 6238 appendix B, SHA-1, T = 59 s: 94287082 (8 digits) -> 287082 (6 digits)
  const secret = require('../totp').base32Encode(Buffer.from('12345678901234567890'));
  assert.equal(totp.codeFor(secret, Math.floor(59 / 30)), '287082');
});

test('BACKUPS: snapshot, keep N, encrypted off-site upload to B2, decrypt restores it', async () => {
  const { createBackups, decryptFile } = require('../backups');
  const { open } = require('../db');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'lumera-bk-'));
  const db = open(path.join(dir, 'lumera.db'));
  db.prepare("INSERT INTO users (email, name, password_hash, created_at) VALUES ('b@example.com', 'B', 'x', 1)").run();
  const uploads = [];
  const fakeB2 = async (url, opts = {}) => {
    if (url.endsWith('b2_authorize_account')) return { ok: true, json: async () => ({ apiUrl: 'https://api.b2.test', authorizationToken: 'acct' }) };
    if (url.endsWith('b2_get_upload_url')) return { ok: true, json: async () => ({ uploadUrl: 'https://up.b2.test/x', authorizationToken: 'up' }) };
    uploads.push({ url, headers: opts.headers, body: opts.body }); return { ok: true, json: async () => ({}) };
  };
  const key = Buffer.alloc(32, 7);
  const b = createBackups({ db, key, fetchImpl: fakeB2, log: quiet, openDb: open,
    config: { DATA_DIR: dir, BACKUP_KEEP: 2, BACKUP_EVERY_HOURS: 0, APP_ENV: 'test', B2_KEY_ID: 'k', B2_APPLICATION_KEY: 's', B2_BUCKET_ID: 'bucket' } });
  for (let i = 0; i < 3; i++) { assert.ok(await b.run()); await new Promise((r) => setTimeout(r, 5)); }
  assert.equal(fs.readdirSync(path.join(dir, 'backups')).length, 2, 'keeps the newest 2');
  assert.equal(uploads.length, 3);
  const up = uploads[0];
  assert.match(decodeURIComponent(up.headers['X-Bz-File-Name']), /^lumera\/test\/lumera-.*\.db\.enc$/);
  assert.ok(!up.body.includes(Buffer.from('b@example.com')), 'the off-site copy is encrypted');
  const restored = path.join(dir, 'restored.db');
  fs.writeFileSync(restored, decryptFile(key, up.body));
  const r = open(restored);
  assert.equal(r.prepare('SELECT email FROM users').get().email, 'b@example.com');
  r.close(); db.close(); b.close();
  fs.rmSync(dir, { recursive: true, force: true });
});
