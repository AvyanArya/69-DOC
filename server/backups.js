'use strict';
// Database snapshots: a consistent copy with VACUUM INTO, an integrity check,
// the newest N kept on the server's disk, and (when Backblaze B2 keys are set)
// an encrypted copy uploaded off-site, so a lost disk is not a lost company.
//
// The off-site copy is the whole database file encrypted with
// DATA_ENCRYPTION_KEY (AES-256-GCM), so B2 only ever holds unreadable bytes.
// Restore it with: node scripts/decrypt-backup.js <file.db.enc> <out.db>
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');

const MAGIC = Buffer.from('LMBK1');   // file format marker

function encryptFile(key, buf) {
  const iv = crypto.randomBytes(12);
  const c = crypto.createCipheriv('aes-256-gcm', key, iv);
  const body = Buffer.concat([c.update(buf), c.final()]);
  return Buffer.concat([MAGIC, iv, c.getAuthTag(), body]);
}
function decryptFile(key, buf) {
  if (!buf.subarray(0, 5).equals(MAGIC)) throw new Error('Not a Lumera encrypted backup.');
  const d = crypto.createDecipheriv('aes-256-gcm', key, buf.subarray(5, 17));
  d.setAuthTag(buf.subarray(17, 33));
  return Buffer.concat([d.update(buf.subarray(33)), d.final()]);
}

// Retention and schedule must be sane numbers: a typo such as BACKUP_KEEP=all
// once turned into NaN and selected every file, the new one included.
function checkSettings({ BACKUP_KEEP, BACKUP_EVERY_HOURS }) {
  if (!Number.isInteger(BACKUP_KEEP) || BACKUP_KEEP < 2 || BACKUP_KEEP > 1000) {
    throw new Error(`BACKUP_KEEP must be a whole number from 2 to 1000 (got ${BACKUP_KEEP}).`);
  }
  if (!Number.isFinite(BACKUP_EVERY_HOURS) || BACKUP_EVERY_HOURS < 0 || BACKUP_EVERY_HOURS > 24 * 31) {
    throw new Error(`BACKUP_EVERY_HOURS must be 0 (off) up to 744 (got ${BACKUP_EVERY_HOURS}).`);
  }
}

// Snapshot the open database into dir. Returns { file, users, bytes }.
// The snapshot just made is never pruned, and at least two are always kept.
function snapshot(db, dir, keep, openDb) {
  if (!Number.isInteger(keep) || keep < 2) throw new Error('Refusing to prune: keep must be a whole number of at least 2.');
  fs.mkdirSync(dir, { recursive: true });
  const stamp = new Date().toISOString().replace(/[:.]/g, '-').replace('T', '_').slice(0, 23);
  const file = path.join(dir, `lumera-${stamp}.db`);
  db.prepare('VACUUM INTO ?').run(file);
  const check = openDb(file);
  const ok = check.prepare('PRAGMA integrity_check').get();
  const users = check.prepare('SELECT COUNT(*) AS n FROM users').get().n;
  check.close();
  if (!ok || Object.values(ok)[0] !== 'ok') { fs.rmSync(file, { force: true }); throw new Error('Backup failed its integrity check'); }
  const mine = path.basename(file);
  const old = fs.readdirSync(dir).filter((f) => /^lumera-.*\.db$/.test(f) && f !== mine).sort().reverse().slice(keep - 1);
  for (const f of old) fs.rmSync(path.join(dir, f), { force: true });
  return { file, users, bytes: fs.statSync(file).size };
}

// Backblaze B2 native API: authorise, get an upload URL, upload. No SDK.
async function uploadB2({ keyId, appKey, bucketId, name, body, fetchImpl = globalThis.fetch }) {
  const timeout = (ms) => { const c = new AbortController(); setTimeout(() => c.abort(), ms).unref(); return c.signal; };
  const auth = await fetchImpl('https://api.backblazeb2.com/b2api/v2/b2_authorize_account', {
    headers: { Authorization: 'Basic ' + Buffer.from(`${keyId}:${appKey}`).toString('base64') }, signal: timeout(15000) });
  if (!auth.ok) throw new Error('B2 authorisation failed: HTTP ' + auth.status);
  const a = await auth.json();
  const up = await fetchImpl(a.apiUrl + '/b2api/v2/b2_get_upload_url', {
    method: 'POST', headers: { Authorization: a.authorizationToken }, body: JSON.stringify({ bucketId }), signal: timeout(15000) });
  if (!up.ok) throw new Error('B2 upload URL failed: HTTP ' + up.status);
  const u = await up.json();
  const put = await fetchImpl(u.uploadUrl, {
    method: 'POST',
    headers: { Authorization: u.authorizationToken, 'X-Bz-File-Name': encodeURIComponent(name), 'Content-Type': 'application/octet-stream',
      'Content-Length': String(body.length), 'X-Bz-Content-Sha1': crypto.createHash('sha1').update(body).digest('hex') },
    body, signal: timeout(120000) });
  if (!put.ok) throw new Error('B2 upload failed: HTTP ' + put.status);
  return true;
}

function createBackups({ db, config, key, fetchImpl, log, openDb }) {
  checkSettings(config);
  const dir = path.join(config.DATA_DIR, 'backups');
  const offsite = !!(config.B2_KEY_ID && config.B2_APPLICATION_KEY && config.B2_BUCKET_ID);
  // Last success times survive a restart, so a missed backup is still noticed.
  const saved = (() => { try { const r = db.prepare("SELECT value FROM app_config WHERE key = '_backup_status'").get(); return r ? JSON.parse(r.value) : {}; } catch (e) { return {}; } })();
  const status = { last: saved.last || null, lastOffsite: saved.lastOffsite || null, error: null, offsite };
  const persist = () => {
    try {
      db.prepare(`INSERT INTO app_config (key, value, updated_at) VALUES ('_backup_status', ?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at`)
        .run(JSON.stringify({ last: status.last, lastOffsite: status.lastOffsite }), Date.now());
    } catch (e) { /* status is informational */ }
  };
  // Overdue when the last good copy is older than two intervals.
  status.overdue = () => {
    if (!(config.BACKUP_EVERY_HOURS > 0)) return false;
    const limitMs = 2 * config.BACKUP_EVERY_HOURS * 3600e3;
    const lastGood = offsite ? status.lastOffsite : status.last;
    return !lastGood || Date.now() - lastGood > limitMs;
  };

  async function run() {
    try {
      const snap = snapshot(db, dir, config.BACKUP_KEEP, openDb);
      status.last = Date.now(); status.error = null; persist();
      log.log(`[lumera] backup: ${snap.users} accounts, ${(snap.bytes / 1024).toFixed(0)} KB -> ${path.basename(snap.file)}`);
      if (offsite) {
        const body = encryptFile(key, fs.readFileSync(snap.file));
        await uploadB2({ keyId: config.B2_KEY_ID, appKey: config.B2_APPLICATION_KEY, bucketId: config.B2_BUCKET_ID,
          name: `lumera/${config.APP_ENV}/${path.basename(snap.file)}.enc`, body, fetchImpl });
        status.lastOffsite = Date.now(); persist();
      }
      return snap;
    } catch (err) {
      status.error = String(err.message || err);
      log.error('[lumera] backup failed: ' + status.error);
      return null;
    }
  }

  let timer = null, first = null;
  if (config.BACKUP_EVERY_HOURS > 0) {
    first = setTimeout(run, 60e3); first.unref();          // a minute after start
    timer = setInterval(run, config.BACKUP_EVERY_HOURS * 3600e3); timer.unref();
  }
  return { run, status, close() { clearTimeout(first); clearInterval(timer); } };
}

module.exports = { createBackups, snapshot, uploadB2, encryptFile, decryptFile, checkSettings };
