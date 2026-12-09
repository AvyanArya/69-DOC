# Lumera launch candidate: start here

Everything from the pre-launch review, in one folder. The code lives on the
branch `claude/lumera-launch-candidate` (in `AvyanArya/lumera` and `AvyanArya/69-DOC`).

| Deliverable | File |
|---|---|
| A. The separate, improved version | This branch. Run it: `npm ci && npm run build && npm start`, then sign up and run `node scripts/make-admin.js <your email>` for the portal. Offline demo: `Lumera-V28.html` |
| B. Technology and skills inventory | [TOOLS.md](TOOLS.md) |
| C. Security audit report | [SECURITY-AUDIT.md](SECURITY-AUDIT.md), evidence in [pentest-results.md](pentest-results.md) |
| D. Launch-readiness checklist (P0–P3) | [LAUNCH-CHECKLIST.md](LAUNCH-CHECKLIST.md) |
| E. Technical documentation | [TECHNICAL.md](TECHNICAL.md) |
| F. Original vs new | [COMPARISON.md](COMPARISON.md) |
| Design system | [../../DESIGN.md](../../DESIGN.md) |
| UI review (ui-craft, unslop) | [UI-REVIEW.md](UI-REVIEW.md) |

## Re-run every check

```bash
npm ci && npm run build
npm test                                                     # 43 API/security/regression tests
CHROMIUM_PATH=/path/to/chrome npm run e2e                    # 48 browser checks
CHROMIUM_PATH=/path/to/chrome node security/pentest.js       # 60 attacks, throwaway server
CHROMIUM_PATH=/path/to/chrome node scripts/qa/admin-check.js # every admin tab
CHROMIUM_PATH=/path/to/chrome node scripts/qa/admin-2fa-check.js   # admin two-step sign-in
CHROMIUM_PATH=/path/to/chrome node scripts/qa/verify-flow-check.js  # email confirmation (email stubbed)
node scripts/qa/load-test.js 1000 50                         # 1,000 members
CHROMIUM_PATH=/path/to/chrome node scripts/qa/responsive.js  # 13 screen sizes
```

All of them start their own server on a temporary database with made-up
accounts. None touches production.
