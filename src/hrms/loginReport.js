/**
 * Login & usage report (administrators only) — pure; tests in loginReport.test.js.
 * Input: hr_login_report(from, to) → { people, logins, screens } (migration 0041).
 *  • a sign-in = one session; its active time = last activity − sign-in, capped (a phone left signed in for
 *    days is not "working" all that time)
 *  • device from the browser text; India time for days.
 */
export const MAX_SESSION_MIN = 12 * 60;

/** a readable device name from the browser text */
export function deviceOf(agent) {
  const a = String(agent || '');
  if (!a) return 'Unknown';
  const kind = /iPhone|iPad|iPod/i.test(a) ? (/iPad/i.test(a) ? 'iPad' : 'iPhone')
    : /Android/i.test(a) ? 'Android'
    : /Windows/i.test(a) ? 'Windows'
    : /Macintosh|Mac OS X/i.test(a) ? 'Mac'
    : /Linux/i.test(a) ? 'Linux' : 'Other';
  const app = /(Edg|EdgA|EdgiOS)\//.test(a) ? 'Edge' : /SamsungBrowser/i.test(a) ? 'Samsung Internet'
    : /(CriOS|Chrome)\//.test(a) ? 'Chrome' : /(FxiOS|Firefox)\//.test(a) ? 'Firefox'
    : /Safari\//.test(a) ? 'Safari' : '';
  return app ? `${kind} · ${app}` : kind;
}

/** 'YYYY-MM-DD' of an ISO time in India */
export function istDay(iso) {
  const t = new Date(new Date(iso).getTime() + 330 * 60000);
  return t.toISOString().slice(0, 10);
}

/** minutes a sign-in was in use (0 when it shows no later activity), capped */
export function activeMinutes(l) {
  const a = Date.parse(l.in), b = Date.parse(l.lastActive || l.in);
  if (!(b > a)) return 0;
  return Math.min(MAX_SESSION_MIN, Math.round((b - a) / 60000));
}

/** "2 h 05 m" */
export function fmtMinutes(m) {
  if (!m) return '—';
  const h = Math.floor(m / 60), mm = m % 60;
  return h ? `${h} h ${String(mm).padStart(2, '0')} m` : `${mm} m`;
}

const ROLE_ORDER = { 'Reporting manager': 0, Staff: 1, Administrator: 2 };

/**
 * Rows per person: { person, signIns, daysActive, firstIn, lastIn, lastActive, activeMin, devices[], screens[{screen,uses}], logins[], status }
 * role: 'all' | 'manager' | 'staff' | 'admin'
 */
export function summarize(data, { role = 'all', includeInactive = false } = {}) {
  const want = { all: null, manager: 'Reporting manager', staff: 'Staff', admin: 'Administrator' }[role] || null;
  const logins = new Map(), screens = new Map();
  for (const l of data.logins || []) (logins.get(l.userId) || logins.set(l.userId, []).get(l.userId)).push(l);
  for (const s of data.screens || []) (screens.get(s.userId) || screens.set(s.userId, []).get(s.userId)).push(s);
  const rows = [];
  for (const p of data.people || []) {
    if (want && p.role !== want) continue;
    if (!includeInactive && p.active === false) continue;
    const ls = (logins.get(p.userId) || []).slice().sort((a, b) => (a.in < b.in ? 1 : -1));
    const sc = screens.get(p.userId) || [];
    const days = new Set();
    ls.forEach(l => { days.add(istDay(l.in)); if (l.lastActive) days.add(istDay(l.lastActive)); });
    sc.forEach(s => days.add(s.day));
    const byScreen = new Map();
    sc.forEach(s => byScreen.set(s.screen, (byScreen.get(s.screen) || 0) + (s.uses || 1)));
    const devices = [...new Set(ls.map(l => deviceOf(l.agent)))];
    const lastActive = ls.reduce((m, l) => (l.lastActive && (!m || l.lastActive > m) ? l.lastActive : m), null);
    rows.push({
      person: p,
      signIns: ls.length,
      daysActive: days.size,
      firstIn: ls.length ? ls[ls.length - 1].in : null,
      lastIn: ls.length ? ls[0].in : null,
      lastActive: lastActive || (sc.length ? sc.reduce((m, s) => (s.last > m ? s.last : m), '') : null),
      activeMin: ls.reduce((t, l) => t + activeMinutes(l), 0),
      devices,
      screens: [...byScreen].map(([screen, uses]) => ({ screen, uses })).sort((a, b) => b.uses - a.uses),
      logins: ls,
      status: ls.length || sc.length ? 'Used' : p.lastSignIn ? 'Not in this period' : 'Never signed in',
    });
  }
  rows.sort((a, b) => (ROLE_ORDER[a.person.role] ?? 9) - (ROLE_ORDER[b.person.role] ?? 9) || b.daysActive - a.daysActive || String(a.person.name).localeCompare(String(b.person.name)));
  return rows;
}

/** headline numbers for the rows shown */
export function totals(rows) {
  return {
    people: rows.length,
    used: rows.filter(r => r.status === 'Used').length,
    notInPeriod: rows.filter(r => r.status === 'Not in this period').length,
    never: rows.filter(r => r.status === 'Never signed in').length,
    signIns: rows.reduce((t, r) => t + r.signIns, 0),
  };
}

/** file name: "<user> Login usage <dd-mm-yyyy> <hh-mm>.xlsx" */
export function loginFileName(userName, now = new Date()) {
  const p = n => String(n).padStart(2, '0');
  const safe = String(userName || 'User').replace(/[\\/:*?"<>|]+/g, ' ').trim() || 'User';
  return `${safe} Login usage ${p(now.getDate())}-${p(now.getMonth() + 1)}-${now.getFullYear()} ${p(now.getHours())}-${p(now.getMinutes())}.xlsx`;
}
