/* Half-day leave and comp-off (pure; tests in leaveExtras.test.js).
 *
 * Half-day leave (leave type HD, `half` 'first' | 'second') is for General Shift staff only (G1 / G2 / G3).
 * Approved, the day takes ½ CL (½ day loss of pay when no CL is left). For the first half, lateness is
 * counted from the middle of the shift.
 *
 * Comp-off: days earned in hr_comp_off (a double shift taken as comp-off instead of extra pay, work on a
 * declared holiday, or a grant from HR such as pending leave), each valid for 60 days. A comp-off leave
 * (type CO) uses one day; pending and approved requests both hold a day, oldest credit first.
 */
export const HALF_DAY = 'HD';
export const COMP_OFF = 'CO';
export const COMP_OFF_VALID_DAYS = 60;

const toMin = (t) => { const [h, m] = String(t || '').split(':').map(Number); return Number.isFinite(h) ? h * 60 + (m || 0) : null; };
const addDays = (iso, n) => { const [y, m, d] = iso.split('-').map(Number); return new Date(Date.UTC(y, m - 1, d + n)).toISOString().slice(0, 10); };

/** half-day leave is offered only to staff whose Staff Master shift is a General Shift */
export function halfDayAllowed(shift) {
  return !!shift && /general/i.test(shift.name || '');
}

/** minutes after midnight from which lateness is counted on a half-day leave day */
export function halfDayStartMin(shift, half) {
  const st = toMin(shift && shift.start), en = toMin(shift && shift.end);
  if (st === null) return 0;
  if (half !== 'first' || en === null) return st;
  const len = en > st ? en - st : en + 1440 - st;
  return st + Math.round(len / 2);
}

export function halfLabel(half) {
  return half === 'first' ? 'first half' : half === 'second' ? 'second half' : 'half day';
}

export function compOffExpiry(earnedOn) {
  return addDays(earnedOn, COMP_OFF_VALID_DAYS);
}

/**
 * credits: [{ id, earnedOn, days, expiresOn }]; leaves: comp-off requests [{ id, date, status }].
 * Each Pending / Approved request uses one day from the oldest credit that was earned on or before its date
 * and has not expired by then. → { available, used, unmatched: [leave ids with no credit], credits: [{ …, left }],
 *   expiringSoon: [{ …, left }] (left > 0, expiring within 14 days of today) }
 */
export function compOffBalance(credits, leaves, today) {
  const list = (credits || []).map(c => ({ ...c, days: Number(c.days) || 0, left: Number(c.days) || 0 }))
    .sort((a, b) => (a.earnedOn < b.earnedOn ? -1 : a.earnedOn > b.earnedOn ? 1 : 0));
  const uses = (leaves || []).filter(l => l.status === 'Pending' || l.status === 'Approved')
    .slice().sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));
  const unmatched = [];
  let used = 0;
  for (const l of uses) {
    let need = 1;
    for (const c of list) {
      if (need <= 0) break;
      if (c.left <= 0 || c.earnedOn > l.date || c.expiresOn < l.date) continue;
      const take = Math.min(c.left, need);
      c.left -= take; need -= take; used += take;
    }
    if (need > 0) unmatched.push(l.id);
  }
  const live = list.filter(c => c.expiresOn >= today);
  const available = live.reduce((t, c) => t + c.left, 0);
  const soon = addDays(today, 14);
  return { available, used, unmatched, credits: list, expiringSoon: live.filter(c => c.left > 0 && c.expiresOn <= soon) };
}
