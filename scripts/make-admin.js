#!/usr/bin/env node
'use strict';
// Grant or remove the admin role, from the server only.
//   node scripts/make-admin.js founder@example.com          make an admin
//   node scripts/make-admin.js founder@example.com --revoke  back to member
// The person must have signed up first. Uses DATA_DIR like the server does.
const path = require('node:path');
const config = require('../server/config');
const { open, setRole } = require('../server/db');

const email = process.argv[2];
if (!email || email.startsWith('-')) {
  console.error('Usage: node scripts/make-admin.js <email> [--revoke]');
  process.exit(2);
}
const role = process.argv.includes('--revoke') ? 'user' : 'admin';
const db = open(path.join(config.DATA_DIR, 'lumera.db'));
const u = setRole(db, email, role);
db.close();
if (!u) { console.error(`No account for ${email}. Sign up on the site first, then run this again.`); process.exit(1); }
console.log(role === 'admin' ? `${u.email} is now an admin.` : `${u.email} is no longer an admin (signed out everywhere).`);
