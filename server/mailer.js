'use strict';
// Outgoing email through Resend's HTTP API (https://resend.com/docs/api-reference/emails/send-email).
// No SDK: one POST with fetch. Without RESEND_API_KEY, MAIL_FROM and
// PUBLIC_URL the mailer reports itself as disabled and sends nothing.
//
// Links in emails are always built from PUBLIC_URL, never from the request's
// Host header, so a forged Host cannot point a reset link at another site.

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

function createMailer({ config, fetchImpl = globalThis.fetch, log = console }) {
  const enabled = !!(config.RESEND_API_KEY && config.MAIL_FROM && config.PUBLIC_URL);

  // Counted so the admin overview can show delivery trouble; never the content.
  const stats = { sent: 0, failed: 0, lastError: null, lastErrorAt: null };
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  // Up to three attempts for network errors, rate limits and provider faults;
  // a rejected message (4xx other than 429) is not retried.
  async function send(msg) {
    if (!enabled) return { sent: false, reason: 'not-configured' };
    let last;
    for (let attempt = 0; attempt < 3; attempt++) {
      if (attempt) await sleep(attempt * (config.MAIL_RETRY_MS ?? 700));
      last = await sendOnce(msg);
      if (last.sent) { stats.sent++; return last; }
      const code = Number(String(last.reason).replace('provider-', '')) || 0;
      if (last.reason !== 'network' && code !== 429 && code < 500) break;
    }
    stats.failed++; stats.lastError = last.reason; stats.lastErrorAt = Date.now();
    return last;
  }

  async function sendOnce({ to, subject, text, html }) {
    const ctl = new AbortController();
    const t = setTimeout(() => ctl.abort(), 8000);
    try {
      const r = await fetchImpl('https://api.resend.com/emails', {
        method: 'POST',
        signal: ctl.signal,
        headers: { Authorization: 'Bearer ' + config.RESEND_API_KEY, 'Content-Type': 'application/json' },
        body: JSON.stringify({ from: config.MAIL_FROM, to: [to], subject, text, html }),
      });
      if (!r.ok) {
        log.error(`[lumera] mail to ${to.replace(/^(.).*@/, '$1***@')} failed: HTTP ${r.status}`);
        return { sent: false, reason: 'provider-' + r.status };
      }
      return { sent: true };
    } catch (err) {
      log.error('[lumera] mail send failed: ' + (err && err.message));
      return { sent: false, reason: 'network' };
    } finally {
      clearTimeout(t);
    }
  }

  const link = (pathAndHash) => (config.PUBLIC_URL || '') + pathAndHash;

  function resetEmail({ name, url, minutes }) {
    const subject = 'Reset your Lumera password';
    const text = `Hi ${name},\n\nSomeone asked to reset the password for your Lumera account. If it was you, open this link to choose a new one:\n\n${url}\n\nIt works once and expires in ${minutes} minutes. If you did not ask for this, ignore this email; your password has not changed.\n\nLumera`;
    const html = `<div style="font-family:system-ui,Segoe UI,Arial,sans-serif;max-width:520px;margin:auto;color:#1d1b2b">
<h2 style="font-weight:600">Reset your Lumera password</h2>
<p>Hi ${esc(name)},</p>
<p>Someone asked to reset the password for your Lumera account. If it was you, choose a new one here:</p>
<p><a href="${esc(url)}" style="display:inline-block;background:#7c3aed;color:#fff;padding:12px 20px;border-radius:999px;text-decoration:none;font-weight:600">Choose a new password</a></p>
<p style="color:#555;font-size:14px">The link works once and expires in ${minutes} minutes. If you did not ask for this, ignore this email; your password has not changed.</p>
</div>`;
    return { subject, text, html };
  }

  const shell = (title, body) => `<div style="font-family:system-ui,Segoe UI,Arial,sans-serif;max-width:520px;margin:auto;color:#1d1b2b">
<h2 style="font-weight:600">${esc(title)}</h2>${body}</div>`;
  const button = (url, label) => `<p><a href="${esc(url)}" style="display:inline-block;background:#7c3aed;color:#fff;padding:12px 20px;border-radius:999px;text-decoration:none;font-weight:600">${esc(label)}</a></p>`;

  function verifyEmail({ name, url, hours }) {
    const subject = 'Confirm your email for Lumera';
    const text = `Hi ${name},\n\nConfirm your email to finish creating your Lumera account:\n\n${url}\n\nThe link expires in ${hours} hours. If you did not sign up, ignore this email and no account will be activated.\n\nLumera`;
    const html = shell('Confirm your email', `<p>Hi ${esc(name)},</p><p>Confirm your email to finish creating your Lumera account.</p>${button(url, 'Confirm my email')}
<p style="color:#555;font-size:14px">The link expires in ${hours} hours. If you did not sign up, ignore this email and no account will be activated.</p>`);
    return { subject, text, html };
  }

  // Sent instead of a second account, so sign-up never says whether an
  // address is already registered.
  function existsEmail({ name, loginUrl, resetUrl }) {
    const subject = 'You already have a Lumera account';
    const text = `Hi ${name},\n\nSomeone tried to create a Lumera account with this email, but you already have one. Log in here: ${loginUrl}\nForgot your password? ${resetUrl}\n\nIf this was not you, you can ignore this email. Nothing has changed.\n\nLumera`;
    const html = shell('You already have an account', `<p>Hi ${esc(name)},</p><p>Someone tried to create a Lumera account with this email, but you already have one.</p>${button(loginUrl, 'Log in')}
<p style="font-size:14px"><a href="${esc(resetUrl)}">Forgot your password?</a></p><p style="color:#555;font-size:14px">If this was not you, ignore this email. Nothing has changed.</p>`);
    return { subject, text, html };
  }

  return { enabled, send, link, resetEmail, verifyEmail, existsEmail, stats };
}

module.exports = { createMailer };
