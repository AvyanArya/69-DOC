'use strict';
// Unauthenticated-but-safe endpoints: health, app config, company logos and
// client error reports.
const { fail, send, readJson, str } = require('../http');
const { decrypt } = require('../security');

// Browser error reports arrive unauthenticated and may carry private context
// in a route or message. Keep only what helps find the bug: the route name
// (no query, no token, no ids), and text with emails, link tokens, query
// strings and long numbers taken out.
const ROUTE_RX = /^#?\/[a-z0-9-]{1,40}(\/[a-z0-9-]{1,40})?/i;
function routeOnly(p) {
  const s = String(p || '').replace(/^.*#/, '#').split('?')[0];
  const m = ROUTE_RX.exec(s);
  return m ? m[0].replace(/^#?/, '#').replace(/\/\d+/g, '/:id') : '';
}
function redact(text, max) {
  return String(text || '')
    .replace(/[^\s@<>"']+@[^\s@<>"']+\.[a-z]{2,}/gi, '[email]')
    .replace(/(token|code|key|secret|password)=[^&\s"']+/gi, '$1=[removed]')
    .replace(/\?[^\s"'#)]+/g, '?[query]')
    .replace(/\b\d{5,}\b/g, '[number]')
    .slice(0, max);
}

// Application configuration and content managed from the admin portal and
// read by every member's app: feature flags, page layout, product updates,
// news headlines and the About/team page.
const CONFIG_KEYS = ['flags', 'layout', 'updates', 'news', 'about'];

function readConfig(db) {
  const out = {};
  for (const k of CONFIG_KEYS) {
    const row = db.prepare('SELECT value FROM app_config WHERE key = ?').get(k);
    out[k] = row ? JSON.parse(row.value) : null;
  }
  return out;
}

function register(router, { db, config, key, mailer, companies, limit, version, requireUser }) {
  // Used by the host's health check and by the app to find the server.
  // 503 if the database cannot be read, so a broken instance is taken out.
  router.get('/api/health', async (ctx) => {
    let dbOk = true;
    // Reading the database is not enough: also prove the encryption key still
    // opens what this database wrote.
    try {
      const kc = db.prepare("SELECT value FROM app_config WHERE key = '_keycheck'").get();
      if (kc) decrypt(key, Buffer.from(kc.value, 'base64'));
    } catch (e) { dbOk = false; }
    send(ctx.res, dbOk ? 200 : 503, { ok: dbOk, service: 'lumera', version, env: config.APP_ENV, time: Date.now() });
  });

  // Admin-managed content, plus the server features the app should show.
  router.get('/api/config', async (ctx) => {
    send(ctx.res, 200, {
      ...readConfig(db),
      server: {
        env: config.APP_ENV,
        mail: mailer.enabled,
        feedback: config.FEEDBACK_ENABLED,
        supportEmail: config.SUPPORT_EMAIL || null,
        minAge: config.MIN_AGE,
      },
    }, { 'Cache-Control': 'no-cache' });
  });

  // Lookups can trigger outbound requests, so they need a signed-in member.
  // JSON metadata for a company name.
  router.get('/api/companies/resolve', requireUser, async (ctx) => {
    if (!limit('co:' + ctx.ip, 120, 60000)) fail(429, 'Too many lookups.');
    const name = str(ctx.query.get('name'), { min: 1, max: 80, name: 'Name' });
    const row = await companies.resolve(name, ctx.query.get('domain'));
    send(ctx.res, 200, { company: companies.publicView(row) });
  });

  // The logo itself, by name: resolves on first request, then serves the cache.
  router.get('/api/companies/logo', requireUser, async (ctx) => {
    if (!limit('co:' + ctx.ip, 120, 60000)) fail(429, 'Too many lookups.');
    const name = str(ctx.query.get('name'), { min: 1, max: 80, name: 'Name' });
    const row = await companies.resolve(name, ctx.query.get('domain'));
    serveLogo(ctx, row);
  });

  router.get('/api/companies/logo/:key', async (ctx) => {
    const row = db.prepare('SELECT * FROM companies WHERE key = ?').get(String(ctx.params.key).slice(0, 64));
    serveLogo(ctx, row);
  });

  function serveLogo(ctx, row) {
    if (!row || row.status !== 'found' || !row.logo) {
      // 404 with a short cache, so the UI shows its monogram and tries again later.
      ctx.res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'public, max-age=3600' });
      ctx.res.end('No logo');
      return;
    }
    const buf = Buffer.from(row.logo);
    ctx.res.writeHead(200, {
      'Content-Type': row.logo_type || 'image/png',
      'Content-Length': buf.length,
      'Cache-Control': 'public, max-age=86400',
      'X-Content-Type-Options': 'nosniff',
      // An SVG served as an image must not run script if opened directly.
      'Content-Security-Policy': "default-src 'none'; style-src 'unsafe-inline'; sandbox",
    });
    ctx.res.end(buf);
  }

  // Front-end crashes, so the admin portal can show what broke.
  router.post('/api/reports/error', async (ctx) => {
    if (!limit('err:' + ctx.ip, 20, 60000)) { send(ctx.res, 202, { ok: true }); return; }
    const b = await readJson(ctx.req, 16 * 1024);
    const message = redact(str(b.message || 'Unknown error', { max: 500, name: 'Message' }), 300);
    const detail = JSON.stringify({
      path: routeOnly(b.path),
      stack: redact(b.stack, 2000),
      ua: String(ctx.req.headers['user-agent'] || '').slice(0, 200),
    });
    db.prepare("INSERT INTO reports (kind, reporter_id, reason, detail, created_at) VALUES ('error', ?, ?, ?, ?)")
      .run(ctx.user ? ctx.user.id : null, message, detail, Date.now());
    send(ctx.res, 202, { ok: true });
  });
}

module.exports = { register, readConfig, CONFIG_KEYS, routeOnly, redact };
