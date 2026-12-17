'use strict';
// The signed-in member's own data: questionnaire answers and figures
// (encrypted at rest), export, password change and account deletion.
const { fail, send, readJson, newPassword } = require('../http');
const { encrypt, decrypt, hashPassword, verifyPassword } = require('../security');
const { userView } = require('./auth');
const { eraseUser } = require('../db');

const STATE_LIMIT = 512 * 1024;
// Only these keys are kept, so the store cannot become a dumping ground.
const STATE_KEYS = ['profile', 'expenses', 'balances', 'onboarded', 'lastUpdated', 'lastPrompt', 'lang',
  'subs', 'goals', 'budgetCustom', 'xp', 'badges', 'netWorth', 'hiddenMembers'];
// Paid plans a member can ask to hear about. Admins see the list in the portal.
const PLANS = ['Pro', 'Premium'];

function register(router, { db, key, limit, requireUser }) {
  // Password checks are deliberately slow (scrypt), so they are rate limited
  // per account as well as being behind a session.
  const slow = (ctx, bucket) => {
    if (!limit(`${bucket}:${ctx.user.id}`, 10, 15 * 60e3)) fail(429, 'Too many attempts. Please wait a few minutes.');
  };
  const readState = (userId) => {
    const row = db.prepare('SELECT payload, updated_at FROM user_state WHERE user_id = ?').get(userId);
    if (!row) return { state: null, updatedAt: 0 };
    return { state: decrypt(key, row.payload), updatedAt: row.updated_at };
  };

  router.get('/api/me/state', requireUser, async (ctx) => {
    send(ctx.res, 200, readState(ctx.user.id));
  });

  router.put('/api/me/state', requireUser, async (ctx) => {
    const b = await readJson(ctx.req, STATE_LIMIT);
    const incoming = b.state && typeof b.state === 'object' ? b.state : null;
    if (!incoming) fail(400, 'Missing state.');
    const clean = {};
    for (const k of STATE_KEYS) if (k in incoming) clean[k] = incoming[k];
    // A tab that was signed in as someone else must not write here.
    if (b.forUser != null && Number(b.forUser) !== ctx.user.id) fail(409, 'This tab belongs to a different account. Reload the page.', 'wrong_account');
    // Optimistic concurrency: a save built on an older copy is refused, so a
    // stale tab cannot overwrite newer changes made elsewhere.
    if (b.baseUpdatedAt != null) {
      const cur = db.prepare('SELECT updated_at FROM user_state WHERE user_id = ?').get(ctx.user.id);
      if (cur && cur.updated_at > Number(b.baseUpdatedAt)) fail(409, 'Your figures changed in another tab or device. Reload to see the latest.', 'stale');
    }
    let now = Date.now();
    const prev = db.prepare('SELECT updated_at FROM user_state WHERE user_id = ?').get(ctx.user.id);
    if (prev && now <= prev.updated_at) now = prev.updated_at + 1;   // strictly increasing revisions
    db.prepare(`INSERT INTO user_state (user_id, payload, updated_at) VALUES (?, ?, ?)
      ON CONFLICT(user_id) DO UPDATE SET payload = excluded.payload, updated_at = excluded.updated_at`)
      .run(ctx.user.id, encrypt(key, clean), now);
    send(ctx.res, 200, { ok: true, updatedAt: now });
  });

  const plansFor = (id) => db.prepare('SELECT plan FROM waitlist WHERE user_id = ? ORDER BY plan').all(id).map((r) => r.plan);

  router.get('/api/me/waitlist', requireUser, async (ctx) => {
    send(ctx.res, 200, { plans: plansFor(ctx.user.id) });
  });

  router.put('/api/me/waitlist', requireUser, async (ctx) => {
    const b = await readJson(ctx.req);
    if (!PLANS.includes(b.plan)) fail(400, 'Unknown plan.');
    if (b.on) db.prepare('INSERT OR IGNORE INTO waitlist (user_id, plan, created_at) VALUES (?, ?, ?)').run(ctx.user.id, b.plan, Date.now());
    else db.prepare('DELETE FROM waitlist WHERE user_id = ? AND plan = ?').run(ctx.user.id, b.plan);
    send(ctx.res, 200, { plans: plansFor(ctx.user.id) });
  });

  // Everything held about the member, as one JSON download (UK GDPR art. 15/20).
  router.get('/api/me/export', requireUser, async (ctx) => {
    const id = ctx.user.id;
    const out = {
      exportedAt: new Date().toISOString(),
      account: userView(ctx.user),
      ...readState(id),
      communityProfile: db.prepare('SELECT display_name, headline, linkedin, listed, updated_at FROM community_profiles WHERE user_id = ?').get(id) || null,
      posts: db.prepare('SELECT id, tag, body, link, created_at FROM posts WHERE user_id = ? ORDER BY id').all(id),
      replies: db.prepare('SELECT id, post_id, body, created_at FROM replies WHERE user_id = ? ORDER BY id').all(id),
      likes: db.prepare('SELECT post_id FROM post_likes WHERE user_id = ?').all(id).map((r) => r.post_id),
      connections: db.prepare('SELECT target_id, created_at FROM connections WHERE user_id = ?').all(id),
      waitlist: db.prepare('SELECT plan, created_at FROM waitlist WHERE user_id = ?').all(id),
      feedback: db.prepare('SELECT kind, message, page, contact, status, created_at FROM feedback WHERE user_id = ? ORDER BY id').all(id),
    };
    send(ctx.res, 200, out, { 'Content-Disposition': 'attachment; filename="lumera-export.json"' });
  });

  router.put('/api/me/password', requireUser, async (ctx) => {
    slow(ctx, 'pw');
    const b = await readJson(ctx.req);
    if (!(await verifyPassword(String(b.current || '').slice(0, 200), ctx.user.password_hash))) fail(400, 'Your current password is not right.');
    const next = newPassword(b.next);
    db.prepare('UPDATE users SET password_hash = ? WHERE id = ?').run(await hashPassword(next), ctx.user.id);
    // Sign out every other device.
    db.prepare('DELETE FROM sessions WHERE user_id = ? AND id != ?').run(ctx.user.id, ctx.sessionId);
    send(ctx.res, 200, { ok: true });
  });

  // Erasure (UK GDPR art. 17). Cascades remove state, posts, likes, replies,
  // connections, waitlist entries and sessions.
  router.delete('/api/me', requireUser, async (ctx) => {
    slow(ctx, 'del');
    const b = await readJson(ctx.req);
    if (!(await verifyPassword(String(b.password || '').slice(0, 200), ctx.user.password_hash))) fail(400, 'Enter your password to delete your account.');
    // Feedback is kept anonymously by design (user_id SET NULL), but the
    // contact details someone typed into it are theirs: remove the lot.
    eraseUser(db, ctx.user.id);
    ctx.res.setHeader('Set-Cookie', 'lm_sid=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0');
    send(ctx.res, 200, { ok: true });
  });
}

module.exports = { register, STATE_KEYS, PLANS };
