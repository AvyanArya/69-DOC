#!/usr/bin/env node
'use strict';
// Turn an off-site backup (lumera-<time>.db.enc, downloaded from Backblaze B2)
// back into a database file. Needs the same DATA_ENCRYPTION_KEY the server used.
//   DATA_ENCRYPTION_KEY=... node scripts/decrypt-backup.js lumera-2027-01-01_03-00-00-000.db.enc restored.db
// Then: stop the server, put restored.db at DATA_DIR/lumera.db (delete the
// -wal and -shm files), start the server.
const fs = require('node:fs');
const config = require('../server/config');
const { loadKey } = require('../server/security');
const { decryptFile } = require('../server/backups');
const [input, output] = process.argv.slice(2);
if (!input || !output) { console.error('Usage: node scripts/decrypt-backup.js <file.db.enc> <out.db>'); process.exit(2); }
if (!config.DATA_ENCRYPTION_KEY) { console.error('Set DATA_ENCRYPTION_KEY to the key the server used.'); process.exit(2); }
const key = loadKey({ ...config, isProd: true });
const buf = decryptFile(key, fs.readFileSync(input));
fs.writeFileSync(output, buf, { mode: 0o600 });
// Prove the copy is usable before anyone relies on it: SQLite's integrity
// check, foreign keys, and the key-check value this key must open.
const { DatabaseSync } = require('node:sqlite');
const { decrypt } = require('../server/security');
const db = new DatabaseSync(output);
const integrity = Object.values(db.prepare('PRAGMA integrity_check').get())[0];
const fk = db.prepare('PRAGMA foreign_key_check').all();
const kc = db.prepare("SELECT value FROM app_config WHERE key = '_keycheck'").get();
let keyOk = !kc;
try { if (kc) keyOk = decrypt(key, Buffer.from(kc.value, 'base64')) === 'lumera-key-check-v1'; } catch (e) { keyOk = false; }
const users = db.prepare('SELECT COUNT(*) AS n FROM users').get().n;
db.close();
if (integrity !== 'ok' || fk.length || !keyOk) {
  console.error(`Restored file FAILED its checks: integrity=${integrity}, foreign-key problems=${fk.length}, key matches=${keyOk}.`);
  process.exit(1);
}
console.log(`Restored ${(buf.length / 1024).toFixed(0)} KB, ${users} accounts, to ${output}. Integrity, foreign keys and key all check out.`);
