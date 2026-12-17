'use strict';
// Consistent snapshot of the Lumera database while the server keeps running.
//
//   node scripts/backup.js                 # DATA_DIR/backups/lumera-<time>.db, keeps the newest 14
//   node scripts/backup.js /mnt/elsewhere  # write somewhere else
//   KEEP=30 node scripts/backup.js
//
// VACUUM INTO writes a complete, compacted copy in one transaction, so it is
// safe with WAL and concurrent writes. The copy is still encrypted the same
// way: restoring it needs the same DATA_ENCRYPTION_KEY, which is NOT in the
// file. Back the key up separately (a password manager or the host's secrets).
//
// Restore: stop the server, replace DATA_DIR/lumera.db with the backup
// (delete lumera.db-wal and lumera.db-shm), start the server.
const fs = require('node:fs');
const path = require('node:path');
const config = require('../server/config');
const { open } = require('../server/db');

const { snapshot } = require('../server/backups');
const dest = path.resolve(process.argv[2] || path.join(config.DATA_DIR, 'backups'));
const keep = Number(process.env.KEEP || 14);
if (!Number.isInteger(keep) || keep < 2) { console.error('KEEP must be a whole number of at least 2.'); process.exit(2); }
const src = path.join(config.DATA_DIR, 'lumera.db');
if (!fs.existsSync(src)) { console.error(`No database at ${src}`); process.exit(1); }
const db = open(src);
try {
  const snap = snapshot(db, dest, keep, open);
  console.log(`Backed up ${snap.users} accounts to ${snap.file} (${(snap.bytes / 1024).toFixed(0)} KB)`);
} catch (err) { console.error(err.message); process.exitCode = 1; }
finally { db.close(); }
