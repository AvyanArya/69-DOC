'use strict';
// Admin API. Every route requires a signed-in account with role 'admin'.
const { fail, send, readJson, str, intId } = require('../http');
const { readConfig, CONFIG_KEYS } = require('./public');
const { newToken, tokenId } = require('../security');
const { eraseUser, closeReportsFor } = require('../db');

function register(router, { db, config, requireAdmin, companies, audit, mailer, backups }) {
  const n = (sql, ...a) => db.prepare(sql).get(...a).n;

  router.get('/api/admin/overview', requireAdmin, async (ctx) => {
    const weekAgo = Date.now() - 7 * 864e5;
    send(ctx.res, 200, {
      users: n('SELECT COUNT(*) AS n FROM users'),
      admins: n("SELECT COUNT(*) AS n FROM users WHERE role = 'admin'"),
      disabled: n("SELECT COUNT(*) AS n FROM users WHERE status = 'disabled'"),
      activeThisWeek: n('SELECT COUNT(*) AS n FROM users WHERE last_login_at > ?', weekAgo),
      onboarded: n('SELECT COUNT(*) AS n FROM user_state'),
      posts: n('SELECT COUNT(*) AS n FROM posts'),
      hiddenPosts: n('SELECT COUNT(*) AS n FROM posts WHERE hidden = 1'),
      openReports: n("SELECT COUNT(*) AS n FROM reports WHERE status = 'open' AND kind != 'error'"),
      openErrors: n("SELECT COUNT(*) AS n FROM reports WHERE status = 'open' AND kind = 'error'"),
      companies: n('SELECT COUNT(*) AS n FROM companies'),
      companiesMissing: n("SELECT COUNT(*) AS n FROM companies WHERE status = 'missing'"),
      openFeedback: n("SELECT COUNT(*) AS n FROM feedback WHERE status = 'open'"),
      server: { env: config.APP_ENV, mail: mailer.enabled, mailStats: { sent: mailer.stats.sent, failed: mailer.stats.failed, lastError: mailer.stats.lastError, lastErrorAt: mailer.stats.lastErrorAt },
        feedback: config.FEEDBACK_ENABLED, sitePassword: !!config.SITE_PASSWORD,
        backups: backups ? { every: config.BACKUP_EVERY_HOURS, last: backups.status.last, offsite: backups.status.offsite, lastOffsite: backups.status.lastOffsite,
          error: backups.status.error, overdue: backups.status.overdue() } : null },
      waitlist: db.prepare('SELECT plan, COUNT(*) AS n FROM waitlist GROUP BY plan').all()
        .reduce((o, r) => { o[r.plan] = r.n; return o; }, {}),
    });
  });

  // "Back up now" from the portal; the same snapshot the schedule takes.
  router.post('/api/admin/backup', requireAdmin, async (ctx) => {
    const snap = await backups.run();
    if (!snap) fail(500, 'The backup failed: ' + (backups.status.error || 'unknown error'));
    audit(ctx.user.id, 'backup.run', `${snap.users} accounts`);
    send(ctx.res, 200, { ok: true, at: backups.status.last, users: snap.users, offsite: backups.status.offsite, lastOffsite: backups.status.lastOffsite });
  });

  // Who asked to hear when a paid plan launches (there is no mail service;
  // the admin downloads the list).
  router.get('/api/admin/waitlist', requireAdmin, async (ctx) => {
    const rows = db.prepare(`SELECT w.plan, w.created_at, u.email, u.name FROM waitlist w
      JOIN users u ON u.id = w.user_id WHERE u.status = 'active' ORDER BY w.plan, w.created_at`).all();
    send(ctx.res, 200, { entries: rows });
  });

  // ---- users ----
  router.get('/api/admin/users', requireAdmin, async (ctx) => {
    const q = String(ctx.query.get('q') || '').trim().slice(0, 80);
    const like = '%' + q.replace(/[%_]/g, '') + '%';
    const page = Math.max(0, Number(ctx.query.get('page')) || 0);
    const rows = db.prepare(`SELECT u.id, u.email, u.name, u.role, u.status, u.created_at, u.last_login_at,
        EXISTS (SELECT 1 FROM user_state s WHERE s.user_id = u.id) AS onboarded,
        (SELECT COUNT(*) FROM posts p WHERE p.user_id = u.id) AS posts
      FROM users u WHERE (:q = '' OR u.email LIKE :like OR u.name LIKE :like)
      ORDER BY u.id DESC LIMIT 51 OFFSET :off`).all({ q, like, off: page * 50 });
    send(ctx.res, 200, { users: rows.slice(0, 50).map((r) => ({ ...r, onboarded: !!r.onboarded })), more: rows.length > 50 });
  });

  router.patch('/api/admin/users/:id', requireAdmin, async (ctx) => {
    const id = intId(ctx.params.id);
    const b = await readJson(ctx.req);
    const u = db.prepare('SELECT * FROM users WHERE id = ?').get(id);
    if (!u) fail(404, 'No such user.');
    if (id === ctx.user.id && (b.role === 'user' || b.status === 'disabled')) fail(400, 'You cannot demote or disable your own account.');
    if (b.role && !['user', 'admin'].includes(b.role)) fail(400, 'Unknown role.');
    if (b.status && !['active', 'disabled'].includes(b.status)) fail(400, 'Unknown status.');
    if (b.role && b.role !== u.role) {
      db.prepare('UPDATE users SET role = ? WHERE id = ?').run(b.role, id);
      // A change of authority takes effect from a fresh sign-in.
      db.prepare('DELETE FROM sessions WHERE user_id = ?').run(id);
    }
    if (b.status) {
      db.prepare('UPDATE users SET status = ? WHERE id = ?').run(b.status, id);
      if (b.status === 'disabled') db.prepare('DELETE FROM sessions WHERE user_id = ?').run(id);
    }
    audit(ctx.user.id, 'user.update', `user #${id} ${JSON.stringify({ role: b.role, status: b.status })}`);
    send(ctx.res, 200, { ok: true });
  });

  // A one-time link the admin sends to the member (there is no mail service).
  router.post('/api/admin/users/:id/reset-link', requireAdmin, async (ctx) => {
    const id = intId(ctx.params.id);
    const u = db.prepare('SELECT email FROM users WHERE id = ?').get(id);
    if (!u) fail(404, 'No such user.');
    const token = newToken();
    const now = Date.now();
    db.prepare('INSERT INTO password_resets (id, user_id, created_by, created_at, expires_at) VALUES (?, ?, ?, ?, ?)')
      .run(tokenId(token), id, ctx.user.id, now, now + 3600e3);
    audit(ctx.user.id, 'user.reset-link', `user #${id}`);
    const pathAndHash = '/app.html#/reset?token=' + token;
    let emailed = false;
    if (mailer.enabled) {
      const full = db.prepare('SELECT name, email FROM users WHERE id = ?').get(id);
      const m = mailer.resetEmail({ name: full.name, url: mailer.link(pathAndHash), minutes: 60 });
      emailed = (await mailer.send({ to: full.email, ...m })).sent;
    }
    // A link that was emailed stays between the server and the member; staff
    // only see it when it could not be sent and must be handed over by hand.
    send(ctx.res, 200, emailed ? { expiresAt: now + 3600e3, emailed } : { path: pathAndHash, expiresAt: now + 3600e3, emailed });
  });

  router.delete('/api/admin/users/:id', requireAdmin, async (ctx) => {
    const id = intId(ctx.params.id);
    if (id === ctx.user.id) fail(400, 'Delete your own account from Settings instead.');
    if (!db.prepare('SELECT 1 FROM users WHERE id = ?').get(id)) fail(404, 'No such user.');
    eraseUser(db, id);
    audit(ctx.user.id, 'user.delete', `user #${id}`);
    send(ctx.res, 200, { ok: true });
  });

  // ---- community moderation ----
  router.get('/api/admin/posts', requireAdmin, async (ctx) => {
    const filter = ctx.query.get('filter') || 'all';
    const where = filter === 'hidden' ? 'p.hidden = 1' : filter === 'reported'
       ? "EXISTS (SELECT 1 FROM reports r WHERE r.kind = 'post' AND r.target_id = p.id AND r.target_created_at = p.created_at AND r.status = 'open')" : '1 = 1';
    const rows = db.prepare(`SELECT p.id, p.tag, p.body, p.link, p.hidden, p.created_at, u.email, u.name,
        (SELECT COUNT(*) FROM reports r WHERE r.kind = 'post' AND r.target_id = p.id AND r.target_created_at = p.created_at AND r.status = 'open') AS reports,
        (SELECT COUNT(*) FROM post_likes l WHERE l.post_id = p.id) AS likes
      FROM posts p JOIN users u ON u.id = p.user_id WHERE ${where} ORDER BY p.id DESC LIMIT 100`).all();
    send(ctx.res, 200, { posts: rows.map((r) => ({ ...r, hidden: !!r.hidden })) });
  });

  router.patch('/api/admin/posts/:id', requireAdmin, async (ctx) => {
    const id = intId(ctx.params.id);
    const b = await readJson(ctx.req);
    if (!db.prepare('SELECT 1 FROM posts WHERE id = ?').get(id)) fail(404, 'No such post.');
    db.prepare('UPDATE posts SET hidden = ? WHERE id = ?').run(b.hidden ? 1 : 0, id);
    if (b.hidden) db.prepare("UPDATE reports SET status = 'resolved', resolved_at = ? WHERE kind = 'post' AND target_id = ? AND status = 'open'").run(Date.now(), id);
    audit(ctx.user.id, b.hidden ? 'post.hide' : 'post.show', String(id));
    send(ctx.res, 200, { ok: true });
  });

  router.delete('/api/admin/posts/:id', requireAdmin, async (ctx) => {
    const id = intId(ctx.params.id);
    closeReportsFor(db, 'post', id);
    if (!db.prepare('DELETE FROM posts WHERE id = ?').run(id).changes) fail(404, 'No such post.');
    audit(ctx.user.id, 'post.delete', String(id));
    send(ctx.res, 200, { ok: true });
  });

  // ---- reports (member reports and client errors) ----
  router.get('/api/admin/reports', requireAdmin, async (ctx) => {
    const status = ctx.query.get('status') === 'resolved' ? 'resolved' : 'open';
    const kind = ctx.query.get('kind') === 'error' ? 'error' : 'member';
    const rows = db.prepare(`SELECT r.*, u.email AS reporter,
        CASE r.kind WHEN 'post' THEN (SELECT body FROM posts WHERE id = r.target_id AND created_at = r.target_created_at)
                    WHEN 'reply' THEN (SELECT body FROM replies WHERE id = r.target_id AND created_at = r.target_created_at) END AS live,
        r.snapshot AS content
      FROM reports r LEFT JOIN users u ON u.id = r.reporter_id
      WHERE r.status = ? AND ${kind === 'error' ? "r.kind = 'error'" : "r.kind != 'error'"}
      ORDER BY r.id DESC LIMIT 200`).all(status);
    send(ctx.res, 200, { reports: rows.map((r) => ({ ...r, content: r.live != null ? r.live : (r.content || (r.kind === 'error' ? null : '(removed)')),
      targetGone: r.kind !== 'error' && r.live == null, live: undefined, detail: r.detail ? safeParse(r.detail) : null })) });
  });

  router.patch('/api/admin/reports/:id', requireAdmin, async (ctx) => {
    const id = intId(ctx.params.id);
    const b = await readJson(ctx.req);
    const status = b.status === 'open' ? 'open' : 'resolved';
    if (!db.prepare('UPDATE reports SET status = ?, resolved_at = ? WHERE id = ?').run(status, status === 'resolved' ? Date.now() : null, id).changes) fail(404, 'No such report.');
    if (b.hideTarget) {
      // Only the exact post or reply that was reported, never a newer one
      // that happens to reuse its id.
      const r = db.prepare('SELECT kind, target_id, target_created_at FROM reports WHERE id = ?').get(id);
      if (r && r.kind === 'post') db.prepare('UPDATE posts SET hidden = 1 WHERE id = ? AND created_at = ?').run(r.target_id, r.target_created_at);
      if (r && r.kind === 'reply') db.prepare('UPDATE replies SET hidden = 1 WHERE id = ? AND created_at = ?').run(r.target_id, r.target_created_at);
    }
    audit(ctx.user.id, 'report.' + status, String(id));
    send(ctx.res, 200, { ok: true });
  });

  // ---- companies (subscription logos) ----
  router.get('/api/admin/companies', requireAdmin, async (ctx) => {
    const rows = db.prepare('SELECT key, name, domain, source, status, locked, checked_at FROM companies ORDER BY status DESC, name LIMIT 500').all();
    send(ctx.res, 200, { companies: rows.map((r) => companies.publicView(r)) });
  });

  router.post('/api/admin/companies', requireAdmin, async (ctx) => {
    const b = await readJson(ctx.req);
    const name = str(b.name, { min: 1, max: 80, name: 'Company name' });
    const key = companies.keyFor(name);
    if (!key) fail(400, 'That name has no letters to work with.');
    const row = b.domain ? await companies.setDomain(key, name, b.domain) : await companies.resolve(name);
    if (!row) fail(400, 'That domain does not look right. Use the form example.com.');
    audit(ctx.user.id, 'company.add', `${name} ${b.domain || ''}`);
    send(ctx.res, 200, { company: companies.publicView(row) });
  });

  router.put('/api/admin/companies/:key', requireAdmin, async (ctx) => {
    const key = String(ctx.params.key).slice(0, 64);
    const b = await readJson(ctx.req);
    const existing = db.prepare('SELECT * FROM companies WHERE key = ?').get(key);
    const name = str(b.name || (existing && existing.name), { min: 1, max: 80, name: 'Company name' });
    const row = await companies.setDomain(key, name, b.domain);
    if (!row) fail(400, 'That domain does not look right. Use the form example.com.');
    audit(ctx.user.id, 'company.set', `${key} -> ${row.domain}`);
    send(ctx.res, 200, { company: companies.publicView(row) });
  });

  router.post('/api/admin/companies/:key/refresh', requireAdmin, async (ctx) => {
    const row = await companies.refresh(String(ctx.params.key).slice(0, 64));
    if (!row) fail(404, 'No such company.');
    send(ctx.res, 200, { company: companies.publicView(row) });
  });

  router.delete('/api/admin/companies/:key', requireAdmin, async (ctx) => {
    db.prepare('DELETE FROM companies WHERE key = ?').run(String(ctx.params.key).slice(0, 64));
    audit(ctx.user.id, 'company.delete', ctx.params.key);
    send(ctx.res, 200, { ok: true });
  });

  // ---- application configuration (feature flags, layout) ----
  router.get('/api/admin/config', requireAdmin, async (ctx) => {
    send(ctx.res, 200, readConfig(db));
  });

  router.put('/api/admin/config', requireAdmin, async (ctx) => {
    // About can carry team photos as data URLs, so allow a larger body here.
    const b = await readJson(ctx.req, 2 * 1024 * 1024);
    const now = Date.now();
    for (const k of CONFIG_KEYS) {
      if (!(k in b)) continue;
      if (b[k] === null) { db.prepare('DELETE FROM app_config WHERE key = ?').run(k); continue; }
      if (typeof b[k] !== 'object') fail(400, `${k} must be an object.`);
      db.prepare(`INSERT INTO app_config (key, value, updated_at, updated_by) VALUES (?, ?, ?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at, updated_by = excluded.updated_by`)
        .run(k, JSON.stringify(b[k]), now, ctx.user.id);
      audit(ctx.user.id, 'config.' + k, '');
    }
    send(ctx.res, 200, readConfig(db));
  });

  // ---- team feedback ----
  router.get('/api/admin/feedback', requireAdmin, async (ctx) => {
    const status = ctx.query.get('status') === 'resolved' ? 'resolved' : 'open';
    const rows = db.prepare(`SELECT f.id, f.kind, f.message, f.page, f.contact, f.user_agent, f.status, f.created_at,
        f.resolved_at, u.email, u.name FROM feedback f LEFT JOIN users u ON u.id = f.user_id
      WHERE f.status = ? ORDER BY f.id DESC LIMIT 300`).all(status);
    send(ctx.res, 200, { feedback: rows });
  });

  router.patch('/api/admin/feedback/:id', requireAdmin, async (ctx) => {
    const id = intId(ctx.params.id);
    const b = await readJson(ctx.req);
    const status = b.status === 'open' ? 'open' : 'resolved';
    const r = db.prepare('UPDATE feedback SET status = ?, resolved_at = ? WHERE id = ?').run(status, status === 'resolved' ? Date.now() : null, id);
    if (!r.changes) fail(404, 'No such feedback.');
    audit(ctx.user.id, 'feedback.' + status, String(id));
    send(ctx.res, 200, { ok: true });
  });

  router.get('/api/admin/audit', requireAdmin, async (ctx) => {
    const rows = db.prepare(`SELECT a.id, a.action, a.target, a.at, u.email AS actor
      FROM audit_log a LEFT JOIN users u ON u.id = a.actor_id ORDER BY a.id DESC LIMIT 200`).all();
    send(ctx.res, 200, { entries: rows });
  });
}

function safeParse(s) { try { return JSON.parse(s); } catch (e) { return null; } }

module.exports = { register };
