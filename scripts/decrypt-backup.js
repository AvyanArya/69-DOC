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
const buf = decryptFile(loadKey({ ...config, isProd: true }), fs.readFileSync(input));
fs.writeFileSync(output, buf, { mode: 0o600 });
console.log(`Restored ${(buf.length / 1024).toFixed(0)} KB to ${output}. The integrity check runs when the server opens it.`);
