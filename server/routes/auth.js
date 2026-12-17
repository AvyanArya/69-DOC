'use strict';
const { fail, send, readJson, cookie, str, email: checkEmail, newPassword } = require('../http');
const { hashPassword, verifyPassword, DUMMY_HASH, newToken, tokenId, encrypt, decrypt } = require('../security');
const totp = require('../totp');

const COOKIE = 'lm_sid';
const RESET_MINUTES = 60;
const VERIFY_HOURS = 24;

// Age from a birth month ("YYYY-MM"), counted conservatively: someone born in
// a month is treated as having their birthday on its last day. Nothing about
// the date is stored, only that the check passed and against which minimum.
function ageFrom(month, now = new Date()) {
  const m = /^(\d{4})-(\d{2})$/.exec(String(month || ''));
  if (!m) return null;
  const y = Number(m[1]), mo = Number(m[2]);
  if (mo < 1 || mo > 12 || y < now.getFullYear() - 120) return null;
  const birthday = new Date(y, mo, 0);              // last day of the birth month
  if (birthday > now) return null;
  let age = now.getFullYear() - birthday.getFullYear();
  const passed = now.getMonth() > birthday.getMonth() || (now.getMonth() === birthday.getMonth() && now.getDate() >= birthday.getDate());
  if (!passed) age -= 1;
  return age;
}

function userView(u) {
  return u && { id: u.id, email: u.email, name: u.name, role: u.role, isAdmin: u.role === 'admin', createdAt: u.created_at,
    twoFactor: !!u.totp_enabled_at };
}

function register(router, { db, config, key, limit, mailer, log }) {
  const ttlMs = config.SESSION_TTL_DAYS * 864e5;

  function startSession(ctx, user) {
    const token = newToken();
    const now = Date.now();
    db.prepare('INSERT INTO sessions (id, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)')
      .run(tokenId(token), user.id, now, now + ttlMs);
    db.prepare('UPDATE users SET last_login_at = ? WHERE id = ?').run(now, user.id);
    // Admin is never granted from an email address: there is no email
    // verification, so whoever signed up first with a listed address would
    // become admin. Admins are made on the server: node scripts/make-admin.js.
    ctx.res.setHeader('Set-Cookie', cookie(COOKIE, token, { maxAge: ttlMs / 1000, secure: config.COOKIE_SECURE }));
  }

  // Per address, and per email for logins, so one client cannot hammer one
  // account and a shared network is not locked out by a single member. The
  // hourly cap stops slow guessing that stays under the per-minute limit.
  function guard(ctx, bucket, emailKey) {
    const ok = limit(`${bucket}:${ctx.ip}`, 30, 60000)
      && (!emailKey || (limit(`${bucket}:${emailKey}`, 8, 60000) && limit(`${bucket}-h:${emailKey}`, 40, 3600e3)));
    if (!ok) fail(429, 'Too many attempts. Please wait a few minutes and try again.');
  }

  router.post('/api/auth/signup', async (ctx) => {
    guard(ctx, 'auth');
    if (!limit('signup-h:' + ctx.ip, 20, 3600e3)) fail(429, 'Too many new accounts from this network. Try again later.');
    const b = await readJson(ctx.req);
    const name = str(b.name, { min: 1, max: 80, name: 'Name' });
    const email = checkEmail(b.email);
    const password = newPassword(b.password);
    if (b.consent !== true) fail(400, 'Please confirm you have read the terms and privacy policy.');
    if (config.REQUIRE_EMAIL_FOR_SIGNUP && !mailer.enabled) fail(503, 'Sign-ups are not open yet. Please try again soon.', 'signup_closed');
    const age = ageFrom(b.birthMonth);
    if (age == null) fail(400, 'Please enter the month and year you were born.', 'birth');
    if (age < config.MIN_AGE) fail(403, `Lumera is for people aged ${config.MIN_AGE} and over.`, 'age');
    const existing = db.prepare('SELECT * FROM users WHERE email = ?').get(email);
    if (existing && mailer.enabled) {
      // With email on, sign-up gives the same answer for new and existing
      // addresses; the owner gets an email instead of anyone learning it exists.
      if (limit('exists-mail:' + email, 3, 3600e3)) {
        const m = mailer.existsEmail({ name: existing.name, loginUrl: mailer.link('/app.html#/login'), resetUrl: mailer.link('/app.html#/forgot') });
        mailer.send({ to: existing.email, ...m }).catch(() => {});
      }
      await hashPassword(password);   // same time taken as a real sign-up
      send(ctx.res, 202, { verify: true, email });
      return;
    }
    if (existing) {
      // Saying an address is taken lets someone test whether a person uses
      // Lumera. Until sign-up confirms the address by email (see LAUNCH.md),
      // keep that answer rare: a few per network per hour, then a generic 429.
      if (!limit('exists-h:' + ctx.ip, 5, 3600e3)) fail(429, 'Too many attempts. Please wait a few minutes and try again.');
      fail(409, 'An account with that email already exists. Log in instead.', 'exists');
    }
    const hash = await hashPassword(password);
    let r;
    try {
      const now = Date.now();
      r = db.prepare(`INSERT INTO users (email, name, password_hash, role, created_at, consent_at, age_checked, verify_required)
        VALUES (?, ?, ?, 'user', ?, ?, ?, ?)`).run(email, name, hash, now, now, config.MIN_AGE, mailer.enabled ? 1 : 0);
    } catch (err) {
      // Two sign-ups for one address at once (a double tap): the second loses
      // the race at the UNIQUE index and gets the normal answer, not a 500.
      if (/UNIQUE constraint failed: users\.email/.test(String(err.message)) && mailer.enabled) { send(ctx.res, 202, { verify: true, email }); return; }
      if (/UNIQUE constraint failed: users\.email/.test(String(err.message))) fail(409, 'An account with that email already exists. Log in instead.', 'exists');
      throw err;
    }
    const user = db.prepare('SELECT * FROM users WHERE id = ?').get(r.lastInsertRowid);
    if (mailer.enabled) {
      sendVerification(user);
      send(ctx.res, 202, { verify: true, email });
      return;
    }
    startSession(ctx, user);
    send(ctx.res, 201, { user: userView(user) });
  });

  function sendVerification(user) {
    const token = newToken();
    const now = Date.now();
    db.prepare("UPDATE email_tokens SET used_at = ? WHERE user_id = ? AND kind = 'verify' AND used_at IS NULL").run(now, user.id);
    db.prepare("INSERT INTO email_tokens (id, user_id, kind, created_at, expires_at) VALUES (?, ?, 'verify', ?, ?)")
      .run(tokenId(token), user.id, now, now + VERIFY_HOURS * 3600e3);
    const m = mailer.verifyEmail({ name: user.name, url: mailer.link('/app.html#/verify?token=' + token), hours: VERIFY_HOURS });
    mailer.send({ to: user.email, ...m }).catch(() => {});
  }

  // The link in the confirmation email. Single use; signs the person in.
  router.post('/api/auth/verify', async (ctx) => {
    guard(ctx, 'verify');
    const b = await readJson(ctx.req);
    const row = db.prepare("SELECT * FROM email_tokens WHERE id = ? AND kind = 'verify'").get(tokenId(String(b.token || '')));
    if (!row || row.used_at || row.expires_at < Date.now()) fail(400, 'This link has expired or was already used. Log in to get a new one.', 'expired');
    const now = Date.now();
    if (db.prepare('UPDATE email_tokens SET used_at = ? WHERE id = ? AND used_at IS NULL').run(now, row.id).changes !== 1) {
      fail(400, 'This link has expired or was already used. Log in to get a new one.', 'expired');
    }
    db.prepare('UPDATE users SET email_verified_at = COALESCE(email_verified_at, ?) WHERE id = ?').run(now, row.user_id);
    const user = db.prepare("SELECT * FROM users WHERE id = ? AND status = 'active'").get(row.user_id);
    if (!user) fail(403, 'This account has been disabled. Contact support.');
    if (user.totp_enabled_at) { send(ctx.res, 200, { verified: true, login: true }); return; }
    startSession(ctx, user);
    send(ctx.res, 200, { verified: true, user: userView(user) });
  });

  // "Send the link again". Same answer whatever the address.
  router.post('/api/auth/resend-verification', async (ctx) => {
    const b = await readJson(ctx.req);
    const email = checkEmail(b.email);
    guard(ctx, 'resend', email);
    const user = db.prepare("SELECT * FROM users WHERE email = ? AND status = 'active'").get(email);
    if (mailer.enabled && user && !user.email_verified_at && limit('verify-h:' + email, 5, 3600e3)) sendVerification(user);
    send(ctx.res, 200, { ok: true });
  });

  router.post('/api/auth/login', async (ctx) => {
    const b = await readJson(ctx.req);
    const email = checkEmail(b.email);
    guard(ctx, 'login', email);
    const password = typeof b.password === 'string' ? b.password.slice(0, 200) : '';
    const user = db.prepare('SELECT * FROM users WHERE email = ?').get(email);
    const ok = await verifyPassword(password, user ? user.password_hash : DUMMY_HASH);
    if (!user || !ok) fail(401, 'That email and password do not match an account.');
    if (user.status !== 'active') fail(403, 'This account has been disabled. Contact support.');
    // Both checks below run only after the password matched, so they reveal
    // nothing to someone who does not know it.
    // With email on, every account confirms its address, including accounts
    // made before email was switched on (they get a link at their next log-in).
    if ((user.verify_required || mailer.enabled) && !user.email_verified_at) {
      if (mailer.enabled && limit('verify-h:' + email, 5, 3600e3)) sendVerification(user);
      fail(403, 'Please confirm your email first. We have sent you a new link.', 'unverified');
    }
    if (user.totp_enabled_at) {
      if (!b.code) fail(401, 'Enter the 6-digit code from your authenticator app.', 'totp_required');
      if (!limit('totp:' + user.id, 6, 5 * 60e3)) fail(429, 'Too many codes tried. Wait a few minutes.');
      const step = totp.verify(decrypt(key, user.totp_secret), b.code, { lastStep: user.totp_last_step });
      if (step == null) fail(401, 'That code is not right, or it was already used. Try the next one.', 'totp_invalid');
      // Advance the last-used step only if no other request used it first.
      const won = db.prepare('UPDATE users SET totp_last_step = ? WHERE id = ? AND (totp_last_step IS NULL OR totp_last_step < ?)').run(step, user.id, step).changes;
      if (won !== 1) fail(401, 'That code is not right, or it was already used. Try the next one.', 'totp_invalid');
    }
    startSession(ctx, user);
    send(ctx.res, 200, { user: userView(user) });
  });

  router.post('/api/auth/logout', async (ctx) => {
    if (ctx.token) db.prepare('DELETE FROM sessions WHERE id = ?').run(tokenId(ctx.token));
    ctx.res.setHeader('Set-Cookie', cookie(COOKIE, '', { maxAge: 0, secure: config.COOKIE_SECURE }));
    send(ctx.res, 200, { ok: true });
  });

  // "Forgot password": emails a one-time link. The answer is the same whether
  // or not the address has an account, so it cannot be used to find members.
  router.post('/api/auth/forgot', async (ctx) => {
    const b = await readJson(ctx.req);
    const email = checkEmail(b.email);
    guard(ctx, 'forgot', email);
    if (!limit('forgot-h:' + email, 5, 3600e3)) fail(429, 'Too many reset emails for this address. Try again in an hour.');
    const user = db.prepare("SELECT * FROM users WHERE email = ? AND status = 'active'").get(email);
    if (user) {
      const token = newToken();
      const now = Date.now();
      // Only the newest self-service link works.
      db.prepare("UPDATE password_resets SET used_at = ? WHERE user_id = ? AND kind = 'self' AND used_at IS NULL").run(now, user.id);
      db.prepare("INSERT INTO password_resets (id, user_id, created_by, created_at, expires_at, kind) VALUES (?, ?, NULL, ?, ?, 'self')")
        .run(tokenId(token), user.id, now, now + RESET_MINUTES * 60e3);
      const link = mailer.link('/app.html#/reset?token=' + token);
      if (mailer.enabled) {
        const m = mailer.resetEmail({ name: user.name, url: link, minutes: RESET_MINUTES });
        mailer.send({ to: user.email, ...m }).catch(() => {});
      } else if (!config.isProd) {
        // Development without email: the link goes to the server log only.
        log.warn(`[lumera] email is not configured; reset link for ${user.email}: ${link}`);
      }
    }
    send(ctx.res, 200, { ok: true, mail: mailer.enabled });
  });

  // Completes a reset link (self-service or admin-issued). Single use, expires.
  router.post('/api/auth/reset', async (ctx) => {
    guard(ctx, 'reset');
    const b = await readJson(ctx.req);
    const password = newPassword(b.password);
    const tid = tokenId(String(b.token || ''));
    const row = db.prepare('SELECT * FROM password_resets WHERE id = ?').get(tid);
    const bad = () => fail(400, 'This reset link has expired or was already used. Ask for a new one.');
    if (!row || row.used_at || row.expires_at < Date.now()) bad();
    // Claim the link before the slow password work: one conditional update,
    // so two requests racing with the same link cannot both succeed.
    const hash = await hashPassword(password);
    db.exec('BEGIN');
    try {
      const claimed = db.prepare('UPDATE password_resets SET used_at = ? WHERE id = ? AND used_at IS NULL AND expires_at >= ?').run(Date.now(), tid, Date.now()).changes;
      if (claimed !== 1) { db.exec('ROLLBACK'); bad(); }
      db.prepare('UPDATE users SET password_hash = ? WHERE id = ?').run(hash, row.user_id);
      db.prepare('UPDATE password_resets SET used_at = ? WHERE user_id = ? AND used_at IS NULL').run(Date.now(), row.user_id);
      db.prepare('DELETE FROM sessions WHERE user_id = ?').run(row.user_id);
      db.exec('COMMIT');
    } catch (err) { if (db.isTransaction) db.exec('ROLLBACK'); throw err; }
    send(ctx.res, 200, { ok: true });
  });

  // ---- Two-step sign-in (TOTP). Offered to admins; required for them when
  // REQUIRE_ADMIN_2FA is on. Setup returns the secret once; it is stored
  // encrypted and only switched on after a correct code.
  const needAdmin = (ctx) => {
    if (!ctx.user) fail(401, 'Please log in to continue.', 'auth');
    if (ctx.user.role !== 'admin') fail(403, 'Admin access only.', 'forbidden');
  };
  router.post('/api/auth/2fa/setup', async (ctx) => {
    needAdmin(ctx);
    if (ctx.user.totp_enabled_at) fail(400, 'Two-step sign-in is already on.');
    const secret = totp.newSecret();
    db.prepare('UPDATE users SET totp_secret = ?, totp_last_step = NULL WHERE id = ?').run(encrypt(key, secret), ctx.user.id);
    send(ctx.res, 200, { secret, uri: totp.uri(secret, ctx.user.email) });
  });
  router.post('/api/auth/2fa/enable', async (ctx) => {
    needAdmin(ctx);
    if (!limit('totp:' + ctx.user.id, 6, 5 * 60e3)) fail(429, 'Too many codes tried. Wait a few minutes.');
    const b = await readJson(ctx.req);
    const u = db.prepare('SELECT totp_secret FROM users WHERE id = ?').get(ctx.user.id);
    if (!u.totp_secret) fail(400, 'Start the setup first.');
    const step = totp.verify(decrypt(key, u.totp_secret), b.code);
    if (step == null) fail(400, 'That code is not right. Check the time on your phone and try the next one.', 'totp_invalid');
    const now = Date.now();
    if (db.prepare('UPDATE users SET totp_enabled_at = ?, totp_last_step = ? WHERE id = ? AND totp_enabled_at IS NULL').run(now, step, ctx.user.id).changes !== 1) {
      fail(400, 'Two-step sign-in is already on.');
    }
    // Sign out every other session: from now on each sign-in needs a code.
    db.prepare('DELETE FROM sessions WHERE user_id = ? AND id != ?').run(ctx.user.id, ctx.sessionId);
    db.prepare('INSERT INTO audit_log (actor_id, action, target, at) VALUES (?, ?, ?, ?)').run(ctx.user.id, '2fa.enable', ctx.user.email, now);
    send(ctx.res, 200, { ok: true });
  });

  // The app's start-up check: 200 either way, so a signed-out visit does not
  // log an error in the browser console.
  router.get('/api/auth/session', async (ctx) => {
    send(ctx.res, 200, { user: ctx.user ? userView(ctx.user) : null });
  });

  router.get('/api/auth/me', async (ctx) => {
    if (!ctx.user) fail(401, 'Not signed in.');
    send(ctx.res, 200, { user: userView(ctx.user) });
  });
}

module.exports = { register, userView, COOKIE };
