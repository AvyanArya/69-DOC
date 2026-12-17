'use strict';
// Every setting the server reads from the environment, in one place.
// BACKEND.md documents each of them; .env.example lists them with defaults.
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..');
const env = process.env;
const flag = (v, fallback) => (v == null || v === '' ? fallback : /^(1|true|yes|on)$/i.test(String(v)));
const list = (v) => String(v || '').split(',').map((s) => s.trim()).filter(Boolean);

const NODE_ENV = env.NODE_ENV || 'development';
const isProd = NODE_ENV === 'production';
// Which deployment this is. Staging and production both run with
// NODE_ENV=production; APP_ENV says whether real people use it.
const APP_ENV = (env.APP_ENV || (isProd ? 'production' : 'development')).toLowerCase();
if (!['production', 'staging', 'development', 'test'].includes(APP_ENV)) {
  throw new Error('APP_ENV must be production, staging or development.');
}
const isPublicProd = APP_ENV === 'production';

module.exports = {
  ROOT,
  NODE_ENV,
  isProd,
  APP_ENV,
  PORT: Number(env.PORT || 8787),
  HOST: env.HOST || (isProd ? '0.0.0.0' : '127.0.0.1'),
  PUBLIC_DIR: path.resolve(env.PUBLIC_DIR || path.join(ROOT, 'public')),
  DATA_DIR: path.resolve(env.DATA_DIR || path.join(ROOT, 'data')),
  // The address people reach the site on, e.g. https://lumera.example.
  // Used to build the links in emails.
  PUBLIC_URL: String(env.PUBLIC_URL || '').replace(/\/+$/, ''),

  // 32 bytes, base64 or hex. Encrypts each user's financial figures at rest.
  DATA_ENCRYPTION_KEY: env.DATA_ENCRYPTION_KEY || '',

  SESSION_TTL_DAYS: Number(env.SESSION_TTL_DAYS || 30),
  // Youngest age allowed to sign up. Confirm with a lawyer for each country
  // you serve (UAE PDPL / DIFC / ADGM; UK GDPR and the Children's Code).
  MIN_AGE: Math.max(13, Number(env.MIN_AGE || 16)),
  // Public sign-up needs working email (so every address is confirmed). On by
  // default for production: without RESEND_API_KEY, MAIL_FROM and PUBLIC_URL,
  // sign-up answers "not open yet" instead of creating unconfirmed accounts.
  REQUIRE_EMAIL_FOR_SIGNUP: flag(env.REQUIRE_EMAIL_FOR_SIGNUP, isPublicProd),
  // Admins must turn on two-step sign-in before using the admin API.
  REQUIRE_ADMIN_2FA: flag(env.REQUIRE_ADMIN_2FA, isProd),
  // Automatic database snapshots (hours between them; 0 turns them off) and how
  // many to keep. Off-site copies go to Backblaze B2 when its keys are set.
  BACKUP_EVERY_HOURS: Number(env.BACKUP_EVERY_HOURS ?? (isProd ? 24 : 0)),
  BACKUP_KEEP: Number(env.BACKUP_KEEP || 14),
  B2_KEY_ID: env.B2_KEY_ID || '',
  B2_APPLICATION_KEY: env.B2_APPLICATION_KEY || '',
  B2_BUCKET_ID: env.B2_BUCKET_ID || '',
  // Behind a TLS-terminating proxy the cookie must still be Secure.
  COOKIE_SECURE: flag(env.COOKIE_SECURE, isProd),
  // Read the client address from X-Forwarded-For (only behind a proxy you run).
  TRUST_PROXY: flag(env.TRUST_PROXY, false),

  // Retired: an email address no longer grants admin (anyone could sign up
  // with it first). Read only so the server can warn that it is ignored.
  ADMIN_EMAILS: list(env.ADMIN_EMAILS).map((e) => e.toLowerCase()),

  // Company logos. Every key is optional; without them the free icon
  // services are used and the UI falls back to a monogram.
  LOGO_DEV_SECRET_KEY: env.LOGO_DEV_SECRET_KEY || '',
  LOGO_DEV_PUBLISHABLE_KEY: env.LOGO_DEV_PUBLISHABLE_KEY || '',
  BRANDFETCH_CLIENT_ID: env.BRANDFETCH_CLIENT_ID || '',
  LOGO_LOOKUPS: flag(env.LOGO_LOOKUPS, true),

  // Email (password reset links). Sent through Resend's HTTP API. Without a
  // key, reset links are written to the server log outside production and
  // members are told to contact support.
  RESEND_API_KEY: env.RESEND_API_KEY || '',
  MAIL_FROM: env.MAIL_FROM || '',
  SUPPORT_EMAIL: env.SUPPORT_EMAIL || '',

  // Lock the whole site behind one password (HTTP Basic, any username).
  // Use it for the team preview; remove it at public launch.
  SITE_PASSWORD: env.SITE_PASSWORD || '',
  // Ask search engines not to index anything. On everywhere except production.
  NOINDEX: flag(env.NOINDEX, !isPublicProd),
  // The in-app "Send feedback" button. On for staging by default.
  FEEDBACK_ENABLED: flag(env.FEEDBACK_ENABLED, APP_ENV !== 'production'),
  // Design previews and the offline single-file build. Never in production.
  SERVE_PREVIEWS: flag(env.SERVE_PREVIEWS, !isPublicProd),
  // One JSON line per API request on stdout.
  LOG_REQUESTS: flag(env.LOG_REQUESTS, isProd),
};
