'use strict';
// Regression tests for the independent V29 launch review (GPT Astra,
// docs/launch/REVIEW-RESPONSE.md). Each test names the finding it guards.
// Run: npm test
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { createApp } = require('../app');
const db = require('../db');
const { routeOnly, redact } = require('../routes/public');
const { snapshot, checkSettings } = require('../backups');

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'lumera-review-'));
const quiet = { warn() {}, error() {}, log() {} };
const mails = [];
const fakeFetch = async (url, opts = {}) => {
  if (String(url) === 'https://api.resend.com/emails') { mails.push(JSON.parse(opts.body)); return { ok: true, status: 200, json: async () => ({}) }; }
  return { ok: false, status: 404, headers: { get: () => '' }, arrayBuffer: async () => Buffer.alloc(0), json: async () => ({}) };
};
const baseConfig = {
  NODE_ENV: 'test', isProd: false, APP_ENV: 'staging', PORT: 0, HOST: '127.0.0.1',
  PUBLIC_DIR: path.join(tmp, 'public'), DATA_DIR: tmp, PUBLIC_URL: 'https://lumera.test',
  DATA_ENCRYPTION_KEY: '77'.repeat(32), SESSION_TTL_DAYS: 30, COOKIE_SECURE: false, TRUST_PROXY: true,
  ADMIN_EMAILS: [], LOGO_LOOKUPS: false, RESEND_API_KEY: '', MAIL_FROM: '', SUPPORT_EMAIL: '',
  SITE_PASSWORD: '', NOINDEX: true, FEEDBACK_ENABLED: true, SERVE_PREVIEWS: false, LOG_REQUESTS: false,
};
fs.mkdirSync(baseConfig.PUBLIC_DIR, { recursive: true });
fs.writeFileSync(path.join(baseConfig.PUBLIC_DIR, 'index.html'), '<!doctype html><title>Lumera</title>');

let server, base, h;
before(async () => {
  h = createApp(baseConfig, { fetchImpl: fakeFetch, log: quiet, dbFile: path.join(tmp, 'review.db') });
  server = http.createServer(h); await new Promise((r) => server.listen(0, '127.0.0.1', r));
  base = `http://127.0.0.1:${server.address().port}`;
});
after(() => { server.close(); h.close(); fs.rmSync(tmp, { recursive: true, force: true }); });

let ipSeq = 1;
function client(ip = `192.0.2.${ipSeq++}`) {
  let jar = '';
  const call = async (method, url, body, headers = {}) => {
    const hd = { 'X-Lumera': '1', 'X-Forwarded-For': ip, 'Content-Type': 'application/json', ...headers };
    if (jar) hd.Cookie = jar;
    const r = await fetch(base + url, { method, headers: hd, body: body === undefined ? undefined : JSON.stringify(body) });
    const set = r.headers.get('set-cookie');
    if (set) jar = set.split(';')[0].endsWith('=') ? '' : set.split(';')[0];
    let data = null; try { data = await r.json(); } catch (e) { /* empty */ }
    return { status: r.status, data };
  };
  call.jar = () => jar;
  return call;
}
const PW = 'a review long password';
async function member(name, email) {
  const c = client();
  const r = await c('POST', '/api/auth/signup', { name, email, password: PW, consent: true, birthMonth: '2001-02' });
  assert.equal(r.status, 201, JSON.stringify(r.data));
  c.id = r.data.user.id; c.email = email;
  return c;
}
async function admin(email) {
  const c = await member('Staff', email);
  db.setRole(h.db, email, 'admin');
  await c('POST', '/api/auth/login', { email, password: PW });
  return c;
}

test('F13: staff deletion and self-deletion leave the same nothing behind', async () => {
  const boss = await admin('boss-f13@example.com');
  const traces = (email, uid) => h.db.prepare(`SELECT
      (SELECT COUNT(*) FROM users WHERE email = ?) +
      (SELECT COUNT(*) FROM feedback WHERE user_id = ? OR contact LIKE ?) +
      (SELECT COUNT(*) FROM reports WHERE reporter_id = ? AND (reason != '' OR detail != '')) +
      (SELECT COUNT(*) FROM audit_log WHERE target LIKE ?) AS n`).get(email, uid, email.split('@')[0] + '%', uid, '%' + email + '%').n;
  const seed = async (c) => {
    await c('POST', '/api/feedback', { kind: 'idea', message: 'please add charts', contact: c.email.split('@')[0] + '.private@example.com' });
    await c('PUT', '/api/community/profile', { displayName: c.email, listed: true });
  };
  const self = await member('Self', 'self-f13@example.com'); await seed(self);
  const gone = await member('Gone', 'gone-f13@example.com'); await seed(gone);
  assert.equal((await self('DELETE', '/api/me', { password: PW })).status, 200);
  assert.equal((await boss('DELETE', `/api/admin/users/${gone.id}`)).status, 200);
  assert.equal(traces('self-f13@example.com', self.id), 0, 'self-deletion');
  assert.equal(traces('gone-f13@example.com', gone.id), 0, 'staff deletion, audit log included');
});

test('F15: a report never moves to a newer post that reuses the id', async () => {
  const boss = await admin('boss-f15@example.com');
  const a = await member('Author A', 'a-f15@example.com');
  const b = await member('Author B', 'b-f15@example.com');
  const reporter = await member('Reporter', 'r-f15@example.com');
  for (const c of [a, b, reporter]) await c('PUT', '/api/community/profile', { displayName: c.email.slice(0, 8), listed: false });
  const p = await a('POST', '/api/community/posts', { body: 'Original reported post' });
  await reporter('POST', '/api/community/report', { kind: 'post', id: p.data.post.id, reason: 'spam' });
  await a('DELETE', `/api/community/posts/${p.data.post.id}`);
  const q = await b('POST', '/api/community/posts', { body: 'A new, innocent post' });
  // Whether or not SQLite reused the id, the open report must not point at it.
  let r = await boss('GET', '/api/admin/reports');
  assert.ok(!r.data.reports.some((x) => x.content === 'A new, innocent post'), 'open reports never show the new post');
  // Even an old report forced back open cannot hide the new post.
  const rep = h.db.prepare("SELECT id FROM reports WHERE kind = 'post' ORDER BY id DESC LIMIT 1").get();
  h.db.prepare("UPDATE reports SET status = 'open', target_id = ? WHERE id = ?").run(q.data.post.id, rep.id);
  r = await boss('GET', '/api/admin/reports');
  const shown = r.data.reports.find((x) => x.id === rep.id);
  assert.equal(shown.targetGone, true); assert.equal(shown.content, 'Original reported post');
  await boss('PATCH', `/api/admin/reports/${rep.id}`, { status: 'resolved', hideTarget: true });
  assert.equal(h.db.prepare('SELECT hidden FROM posts WHERE id = ?').get(q.data.post.id).hidden, 0, 'the new post is untouched');
});

test('F14: the directory is opt-in at the API', async () => {
  const c = await member('Quiet', 'quiet-f14@example.com');
  const r = await c('PUT', '/api/community/profile', { displayName: 'Quiet' });
  assert.equal(r.data.profile.listed, false);
});

test('F16: one staff policy; a role change ends existing sessions; admin sessions are short-lived', async () => {
  const boss = await admin('boss-f16@example.com');
  const target = await member('Target', 'target-f16@example.com');
  assert.equal((await boss('PATCH', `/api/admin/users/${target.id}`, { role: 'admin' })).status, 200);
  assert.equal((await target('GET', '/api/auth/me')).status, 401, 'promotion takes effect from a fresh sign-in');
  // Admin sessions older than 12 hours must sign in again.
  const sid = require('../security').tokenId(decodeURIComponent(boss.jar().split('=')[1]));
  h.db.prepare('UPDATE sessions SET created_at = ? WHERE id = ?').run(Date.now() - 13 * 3600e3, sid);
  const r = await boss('GET', '/api/admin/overview');
  assert.equal(r.status, 401); assert.equal(r.data.code, 'reauth');
});

test('F17: an emailed reset link is never shown to staff', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'lumera-f17-'));
  const h2 = createApp({ ...baseConfig, DATA_DIR: dir, RESEND_API_KEY: 're_test', MAIL_FROM: 'L <hi@lumera.test>', MAIL_RETRY_MS: 1 },
    { fetchImpl: fakeFetch, log: quiet, dbFile: ':memory:' });
  const s2 = http.createServer(h2); await new Promise((r) => s2.listen(0, '127.0.0.1', r));
  const b2 = `http://127.0.0.1:${s2.address().port}`;
  const now = Date.now();
  h2.db.prepare("INSERT INTO users (email, name, password_hash, role, created_at, email_verified_at, totp_enabled_at) VALUES ('st@example.com','St','x','admin',?,?,?)").run(now, now, now);
  h2.db.prepare("INSERT INTO users (email, name, password_hash, created_at, email_verified_at) VALUES ('m@example.com','M','x',?,?)").run(now, now);
  const token = 'tok-' + Math.random().toString(36).slice(2);
  h2.db.prepare('INSERT INTO sessions (id, user_id, created_at, expires_at) VALUES (?, 1, ?, ?)').run(require('../security').tokenId(token), now, now + 3600e3);
  const r = await fetch(b2 + '/api/admin/users/2/reset-link', { method: 'POST', headers: { 'X-Lumera': '1', Cookie: 'lm_sid=' + token } });
  const body = await r.json();
  assert.equal(r.status, 200); assert.equal(body.emailed, true);
  assert.ok(!('path' in body) && !JSON.stringify(body).includes('token='), 'no usable link in the staff response');
  s2.close(); h2.close(); fs.rmSync(dir, { recursive: true, force: true });
});

test('F19: on the public site, sign-up stays closed until email works', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'lumera-f19-'));
  const h3 = createApp({ ...baseConfig, DATA_DIR: dir, REQUIRE_EMAIL_FOR_SIGNUP: true }, { fetchImpl: fakeFetch, log: quiet, dbFile: ':memory:' });
  const s3 = http.createServer(h3); await new Promise((r) => s3.listen(0, '127.0.0.1', r));
  const r = await fetch(`http://127.0.0.1:${s3.address().port}/api/auth/signup`, { method: 'POST', headers: { 'X-Lumera': '1', 'Content-Type': 'application/json' },
    body: JSON.stringify({ name: 'N', email: 'n@example.com', password: PW, consent: true, birthMonth: '2001-01' }) });
  assert.equal(r.status, 503); assert.equal((await r.json()).code, 'signup_closed');
  assert.equal(h3.db.prepare('SELECT COUNT(*) AS n FROM users').get().n, 0);
  s3.close(); h3.close(); fs.rmSync(dir, { recursive: true, force: true });
});

test('F20: single-use links succeed once even when two requests race', async () => {
  const c = await member('Racer', 'racer-f20@example.com');
  const { newToken, tokenId } = require('../security');
  const token = newToken(); const now = Date.now();
  h.db.prepare("INSERT INTO password_resets (id, user_id, created_by, created_at, expires_at, kind) VALUES (?, ?, NULL, ?, ?, 'self')").run(tokenId(token), c.id, now, now + 3600e3);
  const results = await Promise.all(['first new password 1', 'second new password 2'].map((pw) => client()('POST', '/api/auth/reset', { token, password: pw })));
  assert.deepEqual(results.map((r) => r.status).sort(), [200, 400]);
});

test('F21: browser error reports keep the route name, never private context', async () => {
  assert.equal(routeOnly('https://x/app.html#/reset?token=abc123'), '#/reset');
  assert.equal(routeOnly('#/goals/42?x=1'), '#/goals/:id');
  const t = redact('Failed for alex@example.com at /api/x?token=SECRET&y=1 id 1234567', 300);
  assert.ok(!/alex@example|SECRET|1234567/.test(t), t);
  const c = client();
  await c('POST', '/api/reports/error', { message: 'boom for bob@example.com', path: '#/verify?token=abcdef', stack: 'at f (app.html?token=zzz:1:2)' });
  const row = h.db.prepare("SELECT reason, detail FROM reports WHERE kind = 'error' ORDER BY id DESC LIMIT 1").get();
  assert.ok(!/bob@example|abcdef|zzz/.test(row.reason + row.detail), row.reason + row.detail);
});

test('CSRF: the whole origin must match, scheme included', async () => {
  const c = await member('Origin', 'origin@example.com');
  const host = new URL(base).host;
  assert.equal((await c('PUT', '/api/me/waitlist', { plan: 'Pro', on: true }, { Origin: `https://${host}` })).status, 403, 'wrong scheme');
  assert.equal((await c('PUT', '/api/me/waitlist', { plan: 'Pro', on: true }, { Origin: `http://${host}` })).status, 200, 'same origin');
  assert.equal((await c('PUT', '/api/me/waitlist', { plan: 'Pro', on: true }, { Origin: 'https://lumera.test' })).status, 200, 'PUBLIC_URL');
});

test('F22: the server refuses to start with a key that does not match its database', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'lumera-f22-'));
  const file = path.join(dir, 'k.db');
  createApp({ ...baseConfig, DATA_DIR: dir }, { log: quiet, dbFile: file }).close();
  assert.throws(() => createApp({ ...baseConfig, DATA_DIR: dir, DATA_ENCRYPTION_KEY: '88'.repeat(32) }, { log: quiet, dbFile: file }), /does not match this database/);
  createApp({ ...baseConfig, DATA_DIR: dir }, { log: quiet, dbFile: file }).close();
  fs.rmSync(dir, { recursive: true, force: true });
});

test('F23: bad retention settings are refused and the newest backup always survives', () => {
  assert.throws(() => checkSettings({ BACKUP_KEEP: NaN, BACKUP_EVERY_HOURS: 24 }), /BACKUP_KEEP/);
  assert.throws(() => checkSettings({ BACKUP_KEEP: 1, BACKUP_EVERY_HOURS: 24 }), /BACKUP_KEEP/);
  assert.throws(() => checkSettings({ BACKUP_KEEP: 14, BACKUP_EVERY_HOURS: -1 }), /BACKUP_EVERY_HOURS/);
  assert.throws(() => createApp({ ...baseConfig, BACKUP_KEEP: NaN }, { log: quiet, dbFile: ':memory:' }), /BACKUP_KEEP/);
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'lumera-f23-'));
  const bdir = path.join(dir, 'backups'); fs.mkdirSync(bdir);
  fs.writeFileSync(path.join(bdir, 'lumera-2020-01-01_00-00-00-000.db'), 'old');
  fs.writeFileSync(path.join(bdir, 'lumera-2099-01-01_00-00-00-000.db'), 'clock-skewed future name');
  const d = db.open(path.join(dir, 'src.db'));
  assert.throws(() => snapshot(d, bdir, NaN, db.open), /Refusing to prune/);
  const snap = snapshot(d, bdir, 2, db.open);
  const left = fs.readdirSync(bdir);
  assert.ok(left.includes(path.basename(snap.file)), 'the new snapshot is kept even if another name sorts after it');
  assert.equal(left.length, 2);
  d.close(); fs.rmSync(dir, { recursive: true, force: true });
});

test('admin route matrix: every admin route refuses anonymous, members and staff without two-step sign-in', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'lumera-matrix-'));
  const h4 = createApp({ ...baseConfig, DATA_DIR: dir, REQUIRE_ADMIN_2FA: true }, { fetchImpl: fakeFetch, log: quiet, dbFile: ':memory:' });
  const s4 = http.createServer(h4); await new Promise((r) => s4.listen(0, '127.0.0.1', r));
  const b4 = `http://127.0.0.1:${s4.address().port}`;
  const now = Date.now();
  const { tokenId } = require('../security');
  const mk = (email, role, totp) => {
    const id = h4.db.prepare('INSERT INTO users (email, name, password_hash, role, created_at, email_verified_at, totp_enabled_at) VALUES (?,?,?,?,?,?,?)')
      .run(email, 'X', 'x', role, now, now, totp ? now : null).lastInsertRowid;
    const t = 'tok-' + email; h4.db.prepare('INSERT INTO sessions (id, user_id, created_at, expires_at) VALUES (?,?,?,?)').run(tokenId(t), id, now, now + 3600e3);
    return 'lm_sid=' + t;
  };
  const memberC = mk('m@x.test', 'user'), unenrolled = mk('u@x.test', 'admin', false);
  const src = fs.readFileSync(path.join(__dirname, '..', 'routes', 'admin.js'), 'utf8');
  const routes = [...src.matchAll(/router\.(get|post|put|patch|delete)\('(\/api\/admin[^']*)'/g)].map((m) => [m[1].toUpperCase(), m[2].replace(/:(\w+)/g, '1')]);
  assert.ok(routes.length >= 22, `found ${routes.length} admin routes`);
  const before = JSON.stringify(h4.db.prepare('SELECT * FROM app_config ORDER BY key').all()) + h4.db.prepare('SELECT COUNT(*) AS n FROM users').get().n;
  for (const [m, p] of routes) {
    for (const [who, cookie, want] of [['anonymous', '', 401], ['member', memberC, 403], ['staff without 2FA', unenrolled, 403]]) {
      const r = await fetch(b4 + p, { method: m, headers: { 'X-Lumera': '1', 'Content-Type': 'application/json', Cookie: cookie }, body: m === 'GET' ? undefined : '{}' });
      assert.equal(r.status, want, `${m} ${p} as ${who}`);
    }
  }
  const afterState = JSON.stringify(h4.db.prepare('SELECT * FROM app_config ORDER BY key').all()) + h4.db.prepare('SELECT COUNT(*) AS n FROM users').get().n;
  assert.equal(afterState, before, 'nothing changed on rejection');
  s4.close(); h4.close(); fs.rmSync(dir, { recursive: true, force: true });
});

test('F25: a stale tab or another account cannot overwrite saved figures', async () => {
  const c = await member('Rev', 'rev@example.com'); const user = { id: c.id };
  const a = await c('PUT', '/api/me/state', { state: { expenses: { rent: 1 } }, forUser: user.id, baseUpdatedAt: 0 });
  assert.equal(a.status, 200);
  const b = await c('PUT', '/api/me/state', { state: { expenses: { rent: 2 } }, forUser: user.id, baseUpdatedAt: a.data.updatedAt });
  assert.equal(b.status, 200);
  assert.ok(b.data.updatedAt > a.data.updatedAt, 'revisions strictly increase');
  // A second tab still holding revision a is refused.
  const stale = await c('PUT', '/api/me/state', { state: { expenses: { rent: 99 } }, forUser: user.id, baseUpdatedAt: a.data.updatedAt });
  assert.equal(stale.status, 409);
  // A tab that was signed in as a different member is refused.
  const wrong = await c('PUT', '/api/me/state', { state: { expenses: { rent: 77 } }, forUser: user.id + 1000 });
  assert.equal(wrong.status, 409);
  const st = await c('GET', '/api/me/state');
  assert.equal(st.data.state.expenses.rent, 2);
});

test('F04: net worth is kept with the member state', async () => {
  const c = await member('Nw', 'nw@example.com');
  const nw = { a: { cash: 10 }, l: { loans: 50 }, snaps: [{ ym: '2026-12', net: -40 }] };
  assert.equal((await c('PUT', '/api/me/state', { state: { netWorth: nw } })).status, 200);
  assert.deepEqual((await c('GET', '/api/me/state')).data.state.netWorth, nw);
});
