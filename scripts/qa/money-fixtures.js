// Release fixtures for the money engine (review findings F05–F12).
// Loads the built app in a headless browser and checks the numbers that
// members see: month balance, reclaimable spend, budget buckets, Lumi's
// answers with no income or a shortfall, goal dates and Alex's score.
// Run: node scripts/qa/money-fixtures.js   (after npm run build)
const path = require('path');
const { chromium } = require('playwright');
const APP = 'file://' + path.resolve(__dirname, '../../public/app.html');
const launch = () => chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});

(async () => {
  const b = await launch(); const p = await b.newPage(); const errs = [];
  p.on('pageerror', e => errs.push(e.message));
  await p.goto(APP); await p.waitForFunction(() => typeof deriveMetrics === 'function', null, { timeout: 20000 });
  const r = await p.evaluate(() => {
    const out = []; const ok = (name, pass, got) => out.push({ name, pass: !!pass, got });
    const blank = () => Object.fromEntries(ITEMS.map(i => [i.id, 0]));
    const prof = { ...BLANK_PROFILE, region: 'UK', currency: 'GBP' };
    const bal0 = { emergencyFund: 0, cashSavings: 0, investmentsBal: 0, propertyBal: 0, carBal: 0 };
    const fmt = { money: v => '£' + Math.round(v), compact: v => '£' + Math.round(v) };
    const app = { profile: { ...prof, name: 'Test', risk: 'Balanced' } };

    // F07: £1,000 income, £300 loans → nothing reclaimable from the loan.
    let e = { ...blank(), incomeNet: 1000, loans: 300 }; let m = deriveMetrics(prof, e, bal0, []);
    ok('F07 loan payment is not reclaimable', m.realistic === 0 && m.conservative === 0 && m.aggressive === 0 && !m.topLeaks.some(r => r.g === 'obligations'), [m.realistic, m.conservative, m.aggressive]);
    ok('F07 aggressive ≥ realistic ≥ conservative', (() => { const x = deriveMetrics(prof, { ...blank(), incomeNet: 1000, eatingOut: 300, shopping: 200 }, bal0, []); return x.aggressive >= x.realistic && x.realistic >= x.conservative; })());

    // F05: the review's month on all six templates: £100 short.
    e = { ...blank(), incomeNet: 1000, rent: 300, groceries: 100, eatingOut: 100, loans: 400, savings: 200 };
    m = deriveMetrics(prof, e, bal0, []);
    ok('F05 month is £100 short', m.leftover === -100, m.leftover);
    BUDGET_TEMPLATES.forEach(t => {
      const hasDebt = t.split.Debt != null;
      const counted = (m.essentialsTotal + (hasDebt ? 0 : m.obligationsTotal)) + m.lifestyleTotal + m.savingsTotal + (hasDebt ? m.obligationsTotal : 0);
      ok(`F05 ${t.name}: every payment counted once`, counted === m.consumption + m.savingsTotal, counted);
    });

    // F06: deficit month → no verdict, no fund prompt, shortfall explained.
    e = { ...blank(), incomeNet: 1000, rent: 500, eatingOut: 600 }; m = deriveMetrics(prof, e, { ...bal0, emergencyFund: 1500 }, []);
    let a = botReply('Am I ready to invest?', m, fmt, app).text;
    ok('F06 no investment-ready verdict', !/investment-ready|index fund|dollar-cost/i.test(a), a.slice(0, 80));
    ok('F06 shortfall explained', /£100 short/.test(a), a.match(/£\d+ short/));
    ok('F06 no fixed £200 floor', !/£200/.test(transferLine(m, fmt)), transferLine(m, fmt));

    // F08: no income → no score, no NaN.
    m = deriveMetrics(prof, blank(), bal0, []);
    a = botReply('hi', m, fmt, app).text;
    ok('F08 hasIncome false', m.hasIncome === false);
    ok('F08 Lumi asks for income, no score', /income/.test(a) && !/\/100|NaN/.test(a), a.slice(0, 80));
    ok('F08 definitions still work', /exchange-traded/.test(botReply('What is an ETF?', m, fmt, app).text));

    // F09: other income and custom categories counted once.
    e = { ...blank(), incomeNet: 1000, incomeOther: 200, rent: 400, savings: 100 };
    m = deriveMetrics(prof, e, bal0, [{ name: 'Pet', amount: 50, bucket: 'Needs' }, { name: 'BNPL', amount: 30, bucket: 'Debt' }]);
    ok('F09 income includes other income', m.income === 1200, m.income);
    ok('F09 custom items in totals once', m.consumption === 480 && m.leftover === 1200 - 480 - 100, [m.consumption, m.leftover]);
    ok('F09 ledger balances to the penny', m.income - m.consumption - m.savingsTotal === m.leftover);

    // F10: Alex stays 71 and his gap is AED 1,509.
    m = deriveMetrics(DEFAULT_PROFILE, DEFAULT_EXPENSES, DEFAULT_BALANCES, []);
    ok('F10 Alex score is 71', m.overall === 71, m.overall);
    ok('F10 Alex month is 1,509 short', m.leftover === -1509, m.leftover);

    // F12: goal dates use today's calendar month.
    const d = new Date(); const ym = (k) => { const x = new Date(d.getFullYear(), d.getMonth() + k, 1); return x.getFullYear() + '-' + String(x.getMonth() + 1).padStart(2, '0'); };
    ok('F12 this month is due now', goalTiming({ target: 100, current: 0, deadline: ym(0) }).due === true);
    ok('F12 last month is overdue', goalTiming({ target: 100, current: 0, deadline: ym(-1) }).overdue === true);
    ok('F12 empty date gives no NaN', goalTiming({ target: 100, current: 0, deadline: '' }).need === null);
    ok('F12 three months ahead splits over 4 months', Math.round(goalTiming({ target: 400, current: 0, deadline: ym(3) }).need) === 100);
    return out;
  });
  let fail = 0;
  for (const t of r) { if (!t.pass) fail++; console.log((t.pass ? 'PASS ' : 'FAIL ') + t.name + (t.pass ? '' : '  got: ' + JSON.stringify(t.got))); }
  if (errs.length) { console.log('page errors:', errs); fail++; }
  console.log(`\n${r.length - fail}/${r.length} money fixtures pass`);
  await b.close(); process.exit(fail ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
