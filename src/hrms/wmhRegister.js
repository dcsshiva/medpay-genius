/* WMH attendance register (pure; tests in wmhRegister.test.js) — the hospital's monthly register in the HR
 * team's own layout ("SAMPLE - WMH - Attendance - <MONTH>.xlsx"): one row per person, one column per day of
 * the pay cycle with the day's code, then the register's totals as Excel formulas.
 *
 * Codes (as in the register): P present · OFF week off · NH declared holiday · CL casual leave · LOP loss of pay
 * · "/" half-day leave on CL (½ worked + ½ CL) · "\" half day without pay (½ worked + ½ LOP) · COM comp-off ·
 * AL approved leave set by the reporting manager (paid, no CL) · blank = not imported yet / not joined yet.
 */
export const WMH_CODES = [
  ['P', 'Present'], ['OFF', 'Week off'], ['NH', 'Declared holiday'], ['CL', 'Casual leave'], ['LOP', 'Loss of pay'],
  ['/', 'Half-day leave on CL (½ worked + ½ CL)'], ['\\', 'Half day without pay (½ worked + ½ LOP)'],
  ['COM', 'Comp-off (paid)'], ['AL', 'Approved leave set by the reporting manager (paid, no CL)'],
];
export const SUMMARY_HEADS = ['No of Days Worked', 'No of Days NH', 'No of Days OFF', 'No of Days CL', 'No of Days LOP', 'Total No- of days Payable', 'Calender Days'];
const DAY = ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'];
const MONTH = ['JANUARY', 'FEBRUARY', 'MARCH', 'APRIL', 'MAY', 'JUNE', 'JULY', 'AUGUST', 'SEPTEMBER', 'OCTOBER', 'NOVEMBER', 'DECEMBER'];

export const colName = (i) => { let s = ''; for (let n = i + 1; n > 0; n = Math.floor((n - 1) / 26)) s = String.fromCharCode(65 + ((n - 1) % 26)) + s; return s; };
const wd = (iso) => DAY[new Date(iso + 'T00:00:00Z').getUTCDay()];

/** the register code for one computed day (a row of computeCycle) */
export function dayCode(row) {
  if (!row) return '';
  const note = String(row.note || '');
  switch (row.status) {
    case 'H': return row.holidayWorked ? 'P' : 'NH';
    case 'WO': return 'OFF';
    case 'CO': return 'COM';
    case 'AL': return 'AL';
    case 'CL': return row.deduction > 0.5 ? 'LOP' : 'CL';
    case 'A': return row.deduction > 0.5 ? 'LOP' : 'CL';
    case 'P':
      if (row.halfDay) return /half-day leave \([^)]*\) — ½ CL/.test(note) ? '/' : '\\';
      return 'P';
    default: return '';
  }
}

/** the register's own totals, as formulas over the day cells of one row (AL counted as worked: paid, no CL) */
export function summaryFormulas(first, last, r, calendarDays) {
  const R = `${colName(first)}${r}:${colName(last)}${r}`;
  const c = (x) => `COUNTIF(${R},"${x}")`;
  const s = last + 1; // first summary column
  const ref = (k) => `${colName(s + k)}${r}`;
  return [
    `${c('P')}+${c('/')}/2+${c('\\')}/2+${c('COM')}+${c('CAMP')}+${c('OOD')}+${c('AL')}`,
    c('NH'),
    c('OFF'),
    `${c('CL')}+${c('/')}/2`,
    `${c('LOP')}+${c('\\')}/2`,
    `${ref(0)}+${ref(1)}+${ref(2)}+${ref(3)}`,
    String(calendarDays),
  ];
}

/** the same totals worked out here (written as the formula's cached value) */
export function summaryValues(codes, calendarDays) {
  const n = (x) => codes.filter(c => c === x).length;
  const worked = n('P') + n('/') / 2 + n('\\') / 2 + n('COM') + n('CAMP') + n('OOD') + n('AL');
  const nh = n('NH'), off = n('OFF'), cl = n('CL') + n('/') / 2, lop = n('LOP') + n('\\') / 2;
  return [worked, nh, off, cl, lop, worked + nh + off + cl, calendarDays];
}

/** remarks for the month: what the day codes alone do not show */
export function remarksFor(summary) {
  const s = summary || {};
  const out = [];
  if (s.lateLopDays) out.push(`${s.lateLopDays} day LOP for late arrivals (${s.lateCount || 0} late days) — not in Payable`);
  if (s.extraDays) out.push(`${s.extraDays} double-shift day${s.extraDays === 1 ? '' : 's'} paid extra`);
  if (s.clRemaining != null && s.monthlyCL != null) out.push(`CL ${s.clRemaining} of ${s.monthlyCL} left`);
  return out.join('; ') || 'NIL';
}

/**
 * Sheets of the register.
 * people: [{ emp: { empNo, name, department, designation, unitCode, doj }, result: computeCycle(...) }]
 * names: { dept(code), desg(code), unit(code) } · cycle: { start, end, dates } · today: 'YYYY-MM-DD'
 * → [{ name, aoa, merges: [[r1,c1,r2,c2]...] (0-based), formulas: [{ r, c, f, v }], dayCols: [first,last], rows }]
 */
export function buildRegister({ people, names, cycle, today, org = 'WESTMED HOSPITALS' }) {
  const dates = cycle.dates;
  const month = MONTH[Number(cycle.end.slice(5, 7)) - 1];
  const fixed = ['S-NO', 'Department', 'EMP ID', 'Date of Joining', 'EMPLOYEE NAME', 'DESIGNATION'];
  const first = fixed.length, last = first + dates.length - 1;
  const remarksHead = `${month} REMARKS`;
  const byUnit = new Map();
  for (const p of people) {
    const u = p.emp.unitCode || '';
    if (!byUnit.has(u)) byUnit.set(u, []);
    byUnit.get(u).push(p);
  }
  const sheets = [];
  for (const [unit, list] of [...byUnit.entries()].sort((a, b) => String(names.unit(a[0])).localeCompare(String(names.unit(b[0]))))) {
    list.sort((a, b) => String(names.dept(a.emp.department)).localeCompare(String(names.dept(b.emp.department))) || String(a.emp.name).localeCompare(String(b.emp.name)));
    const row1 = new Array(last + 1 + SUMMARY_HEADS.length + 1).fill('');
    row1[1] = org;
    SUMMARY_HEADS.forEach((h, i) => { row1[last + 1 + i] = h; });
    row1[last + 1 + SUMMARY_HEADS.length] = remarksHead;
    const row2 = [...fixed, ...dates.map(d => Number(d.slice(8))), ...new Array(SUMMARY_HEADS.length + 1).fill('')];
    const row3 = [...new Array(first).fill(''), ...dates.map(wd), ...new Array(SUMMARY_HEADS.length + 1).fill('')];
    const aoa = [row1, row2, row3];
    const formulas = [];
    list.forEach((p, i) => {
      const byDate = {};
      ((p.result && p.result.rows) || []).forEach(r => { byDate[r.date] = r; });
      const codes = dates.map(d => (d > today || (p.emp.doj && d < p.emp.doj)) ? '' : dayCode(byDate[d]));
      const r = aoa.length + 1; // 1-based Excel row
      const vals = summaryValues(codes, dates.length);
      summaryFormulas(first, last, r, dates.length).forEach((f, k) => {
        formulas.push(k === SUMMARY_HEADS.length - 1 ? { r: r - 1, c: last + 1 + k, v: dates.length } : { r: r - 1, c: last + 1 + k, f, v: vals[k] });
      });
      aoa.push([i + 1, names.dept(p.emp.department) || '', p.emp.empNo, p.emp.doj || '', p.emp.name, names.desg(p.emp.designation) || '',
        ...codes, ...vals, remarksFor(p.result && p.result.summary)]);
    });
    const merges = [[0, 1, 0, 5], ...[0, 1, 2, 3, 4, 5].map(c => [1, c, 2, c]),
      ...new Array(SUMMARY_HEADS.length + 1).fill(0).map((_, k) => [0, last + 1 + k, 2, last + 1 + k])];
    sheets.push({ name: `${month} - ${names.unit(unit) || 'No unit'}`.slice(0, 31), aoa, merges, formulas, dayCols: [first, last], rows: list.length });
  }
  return sheets;
}

/** "HR Admin WMH 29-12-2026 14-05.xlsx" — the signed-in user's name + WMH + date & time */
export function wmhFileName(userName, now = new Date()) {
  const p = (n) => String(n).padStart(2, '0');
  const who = String(userName || 'User').replace(/[\\/:*?"<>|]+/g, ' ').replace(/\s+/g, ' ').trim() || 'User';
  return `${who} WMH ${p(now.getDate())}-${p(now.getMonth() + 1)}-${now.getFullYear()} ${p(now.getHours())}-${p(now.getMinutes())}.xlsx`;
}
