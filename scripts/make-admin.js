#!/usr/bin/env node
'use strict';
// Grant or remove the admin role, from the server only.
//   node scripts/make-admin.js founder@example.com          make an admin
//   node scripts/make-admin.js founder@example.com --revoke  back to member
//   node scripts/make-admin.js founder@example.com --reset-2fa  lost phone: turn off two-step sign-in
// The person must have signed up first. Uses DATA_DIR like the server does.
const path = require('node:path');
const config = require('../server/config');
const { open, setRole, resetTotp } = require('../server/db');

const email = process.argv[2];
if (!email || email.startsWith('-')) {
  console.error('Usage: node scripts/make-admin.js <email> [--revoke | --reset-2fa]');
  process.exit(2);
}
const db = open(path.join(config.DATA_DIR, 'lumera.db'));
if (process.argv.includes('--reset-2fa')) {
  const r = resetTotp(db, email); db.close();
  if (!r) { console.error(`No account for ${email}.`); process.exit(1); }
  console.log(`Two-step sign-in is off for ${r.email}; they are signed out everywhere and can set it up again.`);
  process.exit(0);
}
const role = process.argv.includes('--revoke') ? 'user' : 'admin';
const u = setRole(db, email, role);
db.close();
if (!u) { console.error(`No account for ${email}. Sign up on the site first, then run this again.`); process.exit(1); }
console.log(role === 'admin' ? `${u.email} is now an admin.` : `${u.email} is no longer an admin (signed out everywhere).`);
