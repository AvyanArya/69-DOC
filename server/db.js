'use strict';
// SQLite through node:sqlite (built into Node 22), so the server has no
// dependencies to install. Migrations run in order on start and are recorded,
// so an existing database is only ever moved forward.
const fs = require('node:fs');
const path = require('node:path');

// node:sqlite prints an ExperimentalWarning on load. The API is stable for what
// we use; the warning only clutters the log, so it is filtered out here.
const origEmit = process.emitWarning;
process.emitWarning = function (warning, ...rest) {
  const text = typeof warning === 'string' ? warning : warning && warning.message;
  if (text && /SQLite is an experimental feature/.test(text)) return;
  return origEmit.call(this, warning, ...rest);
};
const { DatabaseSync } = require('node:sqlite');

const MIGRATIONS = [
  // 1: accounts, sessions, encrypted state, community, companies, config, reports
  `
  CREATE TABLE users (
    id            INTEGER PRIMARY KEY,
    email         TEXT NOT NULL UNIQUE COLLATE NOCASE,
    name          TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user','admin')),
    status        TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','disabled')),
    created_at    INTEGER NOT NULL,
    last_login_at INTEGER
  );

  CREATE TABLE sessions (
    id         TEXT PRIMARY KEY,               -- sha256 of the cookie token
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL
  );
  CREATE INDEX sessions_user ON sessions(user_id);

  -- Questionnaire answers, figures and balances, encrypted (AES-256-GCM).
  CREATE TABLE user_state (
    user_id    INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    payload    BLOB NOT NULL,
    updated_at INTEGER NOT NULL
  );

  CREATE TABLE community_profiles (
    user_id      INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    display_name TEXT NOT NULL,
    headline     TEXT NOT NULL DEFAULT '',
    linkedin     TEXT NOT NULL DEFAULT '',
    listed       INTEGER NOT NULL DEFAULT 1,
    updated_at   INTEGER NOT NULL
  );

  CREATE TABLE posts (
    id         INTEGER PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    tag        TEXT NOT NULL DEFAULT 'Update',
    body       TEXT NOT NULL,
    link       TEXT NOT NULL DEFAULT '',
    hidden     INTEGER NOT NULL DEFAULT 0,
    created_at INTEGER NOT NULL
  );
  CREATE INDEX posts_created ON posts(created_at DESC);

  CREATE TABLE post_likes (
    post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    PRIMARY KEY (post_id, user_id)
  );

  CREATE TABLE replies (
    id         INTEGER PRIMARY KEY,
    post_id    INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    body       TEXT NOT NULL,
    hidden     INTEGER NOT NULL DEFAULT 0,
    created_at INTEGER NOT NULL
  );
  CREATE INDEX replies_post ON replies(post_id, created_at);

  CREATE TABLE connections (
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    target_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at INTEGER NOT NULL,
    PRIMARY KEY (user_id, target_id)
  );

  -- Member reports on posts and replies, plus client-side error reports.
  CREATE TABLE reports (
    id          INTEGER PRIMARY KEY,
    kind        TEXT NOT NULL CHECK (kind IN ('post','reply','error')),
    target_id   INTEGER,
    reporter_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    reason      TEXT NOT NULL DEFAULT '',
    detail      TEXT NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','resolved')),
    created_at  INTEGER NOT NULL,
    resolved_at INTEGER
  );
  CREATE INDEX reports_status ON reports(status, created_at DESC);

  -- Company name -> domain -> logo, resolved once and cached.
  CREATE TABLE companies (
    key        TEXT PRIMARY KEY,               -- normalised name
    name       TEXT NOT NULL,
    domain     TEXT,
    source     TEXT NOT NULL DEFAULT 'auto',
    status     TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('found','missing','pending')),
    logo       BLOB,
    logo_type  TEXT,
    locked     INTEGER NOT NULL DEFAULT 0,     -- set by an admin; never overwritten
    checked_at INTEGER NOT NULL DEFAULT 0
  );

  CREATE TABLE app_config (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    updated_at INTEGER NOT NULL,
    updated_by INTEGER REFERENCES users(id) ON DELETE SET NULL
  );

  CREATE TABLE audit_log (
    id       INTEGER PRIMARY KEY,
    actor_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    action   TEXT NOT NULL,
    target   TEXT NOT NULL DEFAULT '',
    at       INTEGER NOT NULL
  );
  `,
  // 2: one-time password reset links, issued by an admin
  `
  CREATE TABLE password_resets (
    id         TEXT PRIMARY KEY,                -- sha256 of the token in the link
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    used_at    INTEGER
  );
  `,
  // 3: members who asked to hear when a paid plan launches
  `
  CREATE TABLE waitlist (
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    plan       TEXT NOT NULL,
    created_at INTEGER NOT NULL,
    PRIMARY KEY (user_id, plan)
  );
  `,
  // 4: indexes for the lookups and cascading deletes that scanned whole
  // tables, self-service reset links, and team feedback
  `
  CREATE INDEX posts_user ON posts(user_id);
  CREATE INDEX replies_user ON replies(user_id);
  CREATE INDEX post_likes_user ON post_likes(user_id);
  CREATE INDEX connections_target ON connections(target_id);
  CREATE INDEX reports_target ON reports(kind, target_id);
  CREATE INDEX password_resets_user ON password_resets(user_id);
  CREATE INDEX audit_log_at ON audit_log(at);

  -- 'admin': issued from the portal. 'self': requested from "Forgot password".
  ALTER TABLE password_resets ADD COLUMN kind TEXT NOT NULL DEFAULT 'admin' CHECK (kind IN ('admin','self'));

  CREATE TABLE feedback (
    id          INTEGER PRIMARY KEY,
    user_id     INTEGER REFERENCES users(id) ON DELETE SET NULL,
    kind        TEXT NOT NULL CHECK (kind IN ('bug','idea','opinion')),
    message     TEXT NOT NULL,
    page        TEXT NOT NULL DEFAULT '',
    contact     TEXT NOT NULL DEFAULT '',
    user_agent  TEXT NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','resolved')),
    created_at  INTEGER NOT NULL,
    resolved_at INTEGER
  );
  CREATE INDEX feedback_status ON feedback(status, created_at DESC);
  `,
  // 5: launch hardening. Email verification (enforced only for accounts made
  // while email was on), proof of consent and age check (no birth date kept),
  // and two-step sign-in (TOTP) for admins. The TOTP secret is encrypted.
  `
  ALTER TABLE users ADD COLUMN email_verified_at INTEGER;
  ALTER TABLE users ADD COLUMN verify_required INTEGER NOT NULL DEFAULT 0;
  ALTER TABLE users ADD COLUMN consent_at INTEGER;
  ALTER TABLE users ADD COLUMN age_checked INTEGER;
  ALTER TABLE users ADD COLUMN totp_secret BLOB;
  ALTER TABLE users ADD COLUMN totp_enabled_at INTEGER;
  ALTER TABLE users ADD COLUMN totp_last_step INTEGER;

  CREATE TABLE email_tokens (
    id         TEXT PRIMARY KEY,               -- sha256 of the token in the link
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind       TEXT NOT NULL CHECK (kind IN ('verify')),
    created_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    used_at    INTEGER
  );
  CREATE INDEX email_tokens_user ON email_tokens(user_id);
  `,
  // 6: reports remember exactly what was reported. SQLite can reuse the id of
  // the newest row after it is deleted, so a report keeps the target's
  // creation time and a copy of its text; moderation only acts when both still
  // match. Existing reports whose target is newer than the report itself are
  // closed, and the rest are pinned to their target.
  `
  ALTER TABLE reports ADD COLUMN target_created_at INTEGER;
  ALTER TABLE reports ADD COLUMN snapshot TEXT NOT NULL DEFAULT '';
  UPDATE reports SET target_created_at = (SELECT p.created_at FROM posts p WHERE p.id = reports.target_id)
   WHERE kind = 'post' AND (SELECT p.created_at FROM posts p WHERE p.id = reports.target_id) <= reports.created_at;
  UPDATE reports SET target_created_at = (SELECT r.created_at FROM replies r WHERE r.id = reports.target_id)
   WHERE kind = 'reply' AND (SELECT r.created_at FROM replies r WHERE r.id = reports.target_id) <= reports.created_at;
  UPDATE reports SET status = 'resolved', resolved_at = created_at
   WHERE kind != 'error' AND target_created_at IS NULL AND status = 'open';
  `,
];

function open(file) {
  if (file !== ':memory:') fs.mkdirSync(path.dirname(file), { recursive: true });
  const db = new DatabaseSync(file);
  db.exec('PRAGMA foreign_keys = ON;');
  // Wait for a lock rather than failing at once if a backup is reading.
  db.exec('PRAGMA busy_timeout = 5000;');
  if (file !== ':memory:') db.exec('PRAGMA journal_mode = WAL; PRAGMA synchronous = NORMAL;');
  db.exec('CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, applied_at INTEGER NOT NULL);');
  const done = new Set(db.prepare('SELECT version FROM schema_migrations').all().map((r) => r.version));
  MIGRATIONS.forEach((sql, i) => {
    const version = i + 1;
    if (done.has(version)) return;
    db.exec('BEGIN');
    try {
      db.exec(sql);
      db.prepare('INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)').run(version, Date.now());
      db.exec('COMMIT');
    } catch (err) {
      db.exec('ROLLBACK');
      throw err;
    }
  });
  return db;
}

// Grant or remove admin from the server itself (scripts/make-admin.js). Never
// reachable over HTTP, so nobody can make themselves an admin from the site.
function setRole(db, email, role) {
  if (!['user', 'admin'].includes(role)) throw new Error('role must be user or admin');
  const u = db.prepare('SELECT id, email, role FROM users WHERE email = ?').get(String(email).trim());
  if (!u) return null;
  db.prepare('UPDATE users SET role = ? WHERE id = ?').run(role, u.id);
  db.prepare('INSERT INTO audit_log (actor_id, action, target, at) VALUES (NULL, ?, ?, ?)')
    .run('cli.set-role', `${u.email} ${role}`, Date.now());
  // Any change of authority starts from a fresh sign-in.
  db.prepare('DELETE FROM sessions WHERE user_id = ?').run(u.id);
  return { ...u, role };
}

// One erasure routine for both "Delete my account" and an admin deleting an
// account, so the outcome never depends on who pressed the button. In one
// transaction: their feedback (with the contact they typed) goes; reports
// they made lose their free-text reason; open reports about their posts and
// replies are closed and their copied text cleared; then the account and
// everything that cascades from it (state, posts, replies, likes,
// connections, waitlist, sessions, tokens).
function eraseUser(db, userId) {
  db.exec('BEGIN');
  try {
    const now = Date.now();
    db.prepare('DELETE FROM feedback WHERE user_id = ?').run(userId);
    db.prepare("UPDATE reports SET reason = '', detail = '' WHERE reporter_id = ?").run(userId);
    db.prepare(`UPDATE reports SET status = 'resolved', resolved_at = COALESCE(resolved_at, ?), snapshot = ''
      WHERE (kind = 'post' AND target_id IN (SELECT id FROM posts WHERE user_id = ?))
         OR (kind = 'reply' AND target_id IN (SELECT id FROM replies WHERE user_id = ?))`).run(now, userId, userId);
    const r = db.prepare('DELETE FROM users WHERE id = ?').run(userId);
    db.exec('COMMIT');
    return r.changes === 1;
  } catch (err) { db.exec('ROLLBACK'); throw err; }
}

// When a post or reply goes away for any reason, its open reports are closed
// in the same breath, so a later post that reuses the id is never mistaken
// for the reported one.
function closeReportsFor(db, kind, id) {
  db.prepare("UPDATE reports SET status = 'resolved', resolved_at = ? WHERE kind = ? AND target_id = ? AND status = 'open'").run(Date.now(), kind, id);
  if (kind === 'post') {
    db.prepare(`UPDATE reports SET status = 'resolved', resolved_at = ? WHERE kind = 'reply' AND status = 'open'
      AND target_id IN (SELECT id FROM replies WHERE post_id = ?)`).run(Date.now(), id);
  }
}

// Recovery when an admin loses their authenticator: turns two-step sign-in off
// for that account, from the server only (scripts/make-admin.js --reset-2fa).
function resetTotp(db, email) {
  const u = db.prepare('SELECT id, email FROM users WHERE email = ?').get(String(email).trim());
  if (!u) return null;
  db.prepare('UPDATE users SET totp_secret = NULL, totp_enabled_at = NULL, totp_last_step = NULL WHERE id = ?').run(u.id);
  db.prepare('DELETE FROM sessions WHERE user_id = ?').run(u.id);
  db.prepare('INSERT INTO audit_log (actor_id, action, target, at) VALUES (NULL, ?, ?, ?)').run('cli.reset-2fa', u.email, Date.now());
  return u;
}

module.exports = { open, MIGRATIONS, setRole, resetTotp, eraseUser, closeReportsFor };
