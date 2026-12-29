import { supabase } from '@/integrations/supabase/client';
import type { HrCycle, HrData, HrWho } from './types';
import { manageLogin } from './auth';
import { cacheKey, useCached, listsChanged, previousCycleStart } from './listCache.js';
import { personalAllowed, entryKey, stampOf, canReuse, mergePersonal } from './personalCache.js';

/**
 * Live data layer for the ported prototype.
 *
 * The prototype keeps plain in-memory collections (STAFF, ATTENDANCE, TASKS …) and
 * mutates them directly. We load those collections from Supabase, and after every
 * interaction compare them with the last saved snapshot and write only what changed.
 * The collections are mutated in place so the prototype's references stay valid.
 */

const db = supabase as any;
const nz = (v: any) => (v === '' || v === undefined ? null : v);
const num = (v: any, d = 0) => { const x = typeof v === 'string' ? parseFloat(v) : v; return Number.isFinite(x) ? Number(x) : d; };
const time = (v: any) => (v ? String(v).slice(0, 5) : undefined);

export const DEFAULT_PAYROLL_SETTINGS = {
  cycleStartDay: 25,
  pf: { enabled: true, rate: 12, employerRate: 12 },
  esi: { enabled: true, rate: 0.75, ceiling: 21000, employerRate: 3.27 },
  pt: { enabled: true, slabs: [
    { upto: 21000, amount: 0 }, { upto: 30000, amount: 135 }, { upto: 45000, amount: 315 },
    { upto: 60000, amount: 690 }, { upto: 75000, amount: 1025 }, { upto: 99999999, amount: 1250 },
  ] },
  ot: { enabled: true, multiplier: 1.5, graceMin: 15 },
  /** staff login shows salary/deduction/net figures and the payslip only when an admin turns this on */
  staffSalaryVisible: false,
  defaultPermissionHours: 2,
  permissionRoundUpToHours: 4,
  /** every Nth late day in a pay cycle costs lateLopDays of pay (lateRule.js) */
  lateLopEvery: 3,
  lateLopDays: 0.5,
};

// ─────────────── DB row ⇄ prototype object ───────────────
const staffFromRow = (r: any) => ({
  empNo: r.emp_no, name: r.name, designation: r.designation_code ?? '', department: r.department_code ?? '',
  netSalary: num(r.net_salary), username: r.emp_no, active: r.active !== false,
  shiftCode: r.shift_code ?? '', monthlyCL: num(r.monthly_cl, 1), monthlyPermissionHours: num(r.monthly_permission_hours, 2),
  unitCode: r.unit_code ?? '', dbRef: r.db_ref ?? '', unitHistory: Array.isArray(r.unit_history) ? r.unit_history : [],
  role: r.role || 'Staff', pfApplicable: r.pf_applicable ?? false, esiApplicable: r.esi_applicable ?? false,
  otEligible: r.ot_eligible ?? false, otherDeduction: num(r.other_deduction), phone: r.phone ?? '', email: r.email ?? '',
  dob: r.dob ?? '', doj: r.doj ?? '', address: r.address ?? '', reportingManager: r.reporting_manager ?? '',
  bankAccountName: r.bank_account_name ?? '', bankAccountNo: r.bank_account_no ?? '', bankIfsc: r.bank_ifsc ?? '', bankName: r.bank_name ?? '',
  uanNo: r.uan_no ?? '', esicNo: r.esic_no ?? '', earnings: Array.isArray(r.earnings) ? r.earnings : [], tds: num(r.tds),
  cycleAdjustments: r.cycle_adjustments && typeof r.cycle_adjustments === 'object' ? r.cycle_adjustments : {},
  weeklyOff: r.weekly_off ?? '',
  multiUnit: r.multi_unit === true,
});
const staffToRow = (s: any) => ({
  emp_no: s.empNo, db_ref: nz(s.dbRef), name: s.name, role: s.role || 'Staff', reporting_manager: s.reportingManager || '',
  designation_code: nz(s.designation), department_code: nz(s.department), unit_code: nz(s.unitCode), shift_code: nz(s.shiftCode),
  net_salary: num(s.netSalary), monthly_cl: num(s.monthlyCL, 1), monthly_permission_hours: num(s.monthlyPermissionHours, 2),
  pf_applicable: !!s.pfApplicable, esi_applicable: !!s.esiApplicable, ot_eligible: !!s.otEligible,
  other_deduction: num(s.otherDeduction), phone: s.phone || '', email: s.email || '', dob: nz(s.dob), doj: nz(s.doj),
  address: s.address || '', unit_history: s.unitHistory || [], active: true, updated_at: new Date().toISOString(),
  bank_account_name: s.bankAccountName || '', bank_account_no: s.bankAccountNo || '', bank_ifsc: s.bankIfsc || '', bank_name: s.bankName || '',
  uan_no: s.uanNo || '', esic_no: s.esicNo || '', earnings: s.earnings || [], tds: num(s.tds), cycle_adjustments: s.cycleAdjustments || {},
  weekly_off: s.weeklyOff || '',
  multi_unit: s.multiUnit === true,
});
const attToRow = (empNo: string, r: any) => ({
  emp_no: empNo, date: r.date, status: r.status, in_time: nz(r.in), out_time: nz(r.out), perm_min: r.permMin ?? null,
});
const taskFromRow = (r: any) => {
  const t: any = {
    id: r.id, title: r.title, description: r.description || '', assignedTo: r.assigned_to, assignedBy: r.assigned_by,
    createdDate: r.created_date || '', dueDate: r.due_date || '', priority: r.priority, status: r.status,
    reviewNote: r.review_note || '', employeeResponseNote: r.employee_response_note || '', completionNote: r.completion_note || '',
    completionDate: r.completion_date || '', templateId: r.template_id ?? null,
  };
  if (r.reviewed_by) t.reviewedBy = r.reviewed_by;
  if (r.reviewed_on) t.reviewedOn = r.reviewed_on;
  return t;
};
const taskToRow = (t: any) => ({
  title: t.title, description: t.description || '', assigned_to: t.assignedTo, assigned_by: t.assignedBy,
  created_date: nz(t.createdDate), due_date: nz(t.dueDate), priority: t.priority || 'Medium', status: t.status,
  employee_response_note: t.employeeResponseNote || '', completion_note: t.completionNote || '', completion_date: nz(t.completionDate),
  review_note: t.reviewNote || '', reviewed_by: nz(t.reviewedBy), reviewed_on: nz(t.reviewedOn), template_id: nz(t.templateId),
});
const leaveFromRow = (r: any) => {
  const l: any = {
    id: r.id, empNo: r.emp_no, type: r.type, appliedOn: r.applied_on || '', date: r.date, reason: r.reason || '',
    status: r.status, reportingManager: r.reporting_manager || '', altEmpNo: r.alt_emp_no || '',
  };
  if (r.hours != null) l.hours = r.hours;
  if (r.decided_by) l.decidedBy = r.decided_by;
  if (r.decided_on) l.decidedOn = r.decided_on;
  if (r.revoked_by) l.revokedBy = r.revoked_by;
  if (r.revoked_on) l.revokedOn = r.revoked_on;
  if (r.revoke_reason) l.revokeReason = r.revoke_reason;
  if (r.prev_attendance) l.prevAttendance = r.prev_attendance;
  if (r.half) l.half = r.half;
  return l;
};
const compOffFromRow = (r: any) => ({
  id: Number(r.id), empNo: r.emp_no, earnedOn: r.earned_on, kind: r.kind, days: num(r.days, 1), reason: r.reason || '',
  expiresOn: r.expires_on, createdBy: r.created_by || '', createdAt: r.created_at,
});
const leaveToRow = (l: any) => ({
  emp_no: l.empNo, type: l.type, applied_on: nz(l.appliedOn), date: l.date, hours: l.hours ?? null, reason: l.reason || '',
  status: l.status, reporting_manager: l.reportingManager || '', alt_emp_no: l.altEmpNo || '',
  decided_by: nz(l.decidedBy), decided_on: nz(l.decidedOn),
  revoked_by: nz(l.revokedBy), revoked_on: nz(l.revokedOn), revoke_reason: nz(l.revokeReason),
  prev_attendance: l.prevAttendance ?? null,
  half: l.half || null,
});
const shiftFromRow = (r: any) => ({
  code: r.code, letter: r.letter, name: r.name, start: time(r.start_time), end: time(r.end_time),
  allowedLateMin: num(r.allowed_late_min, 15), allowedExtraLateMin: num(r.allowed_extra_late_min, 15),
  extraLateMaxPerMonth: num(r.extra_late_max_per_month, 3), suspended: r.active === false,
  allowedDesignations: Array.isArray(r.allowed_designations) && r.allowed_designations.length ? r.allowed_designations : null,
  allowedDepartments: Array.isArray(r.allowed_departments) && r.allowed_departments.length ? r.allowed_departments : null,
  payDays: num(r.pay_days, 1) || 1,
});
const shiftToRow = (s: any, i: number) => ({
  code: s.code, name: s.name, letter: s.letter || '', start_time: s.start, end_time: s.end,
  allowed_late_min: num(s.allowedLateMin), allowed_extra_late_min: num(s.allowedExtraLateMin),
  extra_late_max_per_month: num(s.extraLateMaxPerMonth), sort_order: i, active: !s.suspended,
  allowed_designations: s.allowedDesignations || null,
  allowed_departments: s.allowedDepartments || null,
  pay_days: Math.max(1, num(s.payDays, 1) || 1),
});

// ─────────────── collections that get synced ───────────────
type Entry = { key: string; row: any; obj?: any };
interface Collection {
  name: string;
  table: string;
  pk: string[];
  entries(d: HrData): Entry[];
  /** 'upsert' for tables the editor may insert into; 'rows' for per-row insert/update (tasks, leave) */
  mode: 'upsert' | 'rows';
  softDelete?: boolean;
}

const COLLECTIONS: Collection[] = [
  { name: 'units', table: 'hr_units', pk: ['code'], mode: 'upsert',
    entries: d => d.UNITS.map((u, i) => ({ key: u.code, row: { code: u.code, name: u.name, sort_order: i, active: !u.suspended } })) },
  { name: 'departments', table: 'hr_departments', pk: ['code'], mode: 'upsert',
    entries: d => d.DEPARTMENTS.map((u, i) => ({ key: u.code, row: { code: u.code, name: u.name, sort_order: i, active: !u.suspended } })) },
  { name: 'designations', table: 'hr_designations', pk: ['code'], mode: 'upsert',
    entries: d => d.DESIGNATIONS.map((u, i) => ({ key: u.code, row: { code: u.code, name: u.name, sort_order: i, active: !u.suspended } })) },
  { name: 'shifts', table: 'hr_shifts', pk: ['code'], mode: 'upsert',
    entries: d => d.SHIFT_MASTER.map((s, i) => ({ key: s.code, row: shiftToRow(s, i) })) },
  { name: 'settings', table: 'hr_settings', pk: ['id'], mode: 'upsert',
    entries: d => [{ key: '1', row: { id: 1, payroll: d.PAYROLL_SETTINGS } }] },
  { name: 'holidays', table: 'hr_holidays', pk: ['date'], mode: 'upsert',
    entries: d => d.HOLIDAYS.map(h => ({ key: h.date, row: { date: h.date, name: h.name, active: !h.suspended } })) },
  { name: 'templates', table: 'hr_task_templates', pk: ['id'], mode: 'upsert',
    entries: d => d.TASK_TEMPLATES.map((t, i) => ({ key: t.id, row: { id: t.id, title: t.title, description: t.description || '', sort_order: i, active: !t.suspended } })) },
  { name: 'staff', table: 'hr_staff', pk: ['emp_no'], mode: 'upsert', softDelete: true,
    entries: d => d.STAFF.map(s => ({ key: s.empNo, row: staffToRow(s), obj: s })) },
  { name: 'attendance', table: 'hr_attendance', pk: ['emp_no', 'date'], mode: 'upsert',
    entries: d => Object.entries(d.ATTENDANCE).flatMap(([emp, a]) => a.records.map(r => ({ key: emp + '|' + r.date, row: attToRow(emp, r) }))) },
  { name: 'roster', table: 'hr_roster', pk: ['emp_no', 'date'], mode: 'upsert',
    entries: d => Object.entries(d.ROSTER).map(([k, code]) => { const [emp, date] = k.split('|'); return { key: k, row: { emp_no: emp, date, shift_code: code } }; }) },
  { name: 'tasks', table: 'hr_tasks', pk: ['id'], mode: 'rows',
    entries: d => d.TASKS.map(t => ({ key: t.id, row: taskToRow(t), obj: t })) },
  { name: 'leaves', table: 'hr_leaves', pk: ['id'], mode: 'rows',
    entries: d => d.LEAVES.map(l => ({ key: l.id, row: leaveToRow(l), obj: l })) },
];

// fields that change on every serialisation and must not count as edits
const comparable = (row: any) => { const { updated_at, ...rest } = row; return JSON.stringify(rest); };
const TEMP = '~new-';

/** every row, 1000 per request; `parallel` pages are asked for at the same time (large tables) */
async function fetchAll(build: () => any, parallel = 1): Promise<any[]> {
  const out: any[] = [];
  for (let from = 0; ; from += 1000 * parallel) {
    const pages = await Promise.all(Array.from({ length: parallel }, (_, i) => build().range(from + i * 1000, from + i * 1000 + 999)));
    let done = false;
    for (const { data, error } of pages) {
      if (error) throw error;
      if (done) continue;
      out.push(...(data || []));
      if (!data || data.length < 1000) done = true;
    }
    if (done) break;
  }
  return out;
}

/** 'YYYY-MM-DD' moved by n days */
function shiftDay(iso: string, n: number) {
  const [y, m, d] = iso.split('-').map(Number);
  return new Date(Date.UTC(y, m - 1, d + n)).toISOString().slice(0, 10);
}

/** the device copy of the shared lists (see listCache.js); never full staff records */
function readCache(key: string): any {
  try { return JSON.parse(localStorage.getItem(key) || 'null'); } catch { return null; }
}
function writeCache(key: string, value: any) {
  try {
    for (let i = localStorage.length - 1; i >= 0; i--) {
      const k = localStorage.key(i);
      if (k && k.startsWith('hrCache:') && k !== key && k.split(':')[3] === key.split(':')[3]) localStorage.removeItem(k); // older app versions of this account
    }
    localStorage.setItem(key, JSON.stringify(value));
  } catch { /* storage full or blocked: work without the cache */ }
}

export function createStore() {
  const data: HrData = {
    STAFF: [], ATTENDANCE: {}, TASKS: [], LEAVES: [], UNITS: [], DEPARTMENTS: [], DESIGNATIONS: [],
    SHIFT_MASTER: [], PAYROLL_SETTINGS: JSON.parse(JSON.stringify(DEFAULT_PAYROLL_SETTINGS)),
    HOLIDAYS: [], TASK_TEMPLATES: [], ROSTER: {},
    PAYROLL: { run: null, payslips: {} },
    SUSPENDED_STAFF: [],
    COMP_OFF: [],
  };
  const snapshot: Record<string, Map<string, string>> = {};
  let who: HrWho | null = null;
  let tempSeq = 0;
  let syncing = false;
  let again = false;
  const loginsPending = new Map<string, string>(); // new staff → first password
  // device cache of the shared lists + the server's change stamps for them
  let versions: Record<string, string> | null = null;
  let cacheId = '';
  let cache: any = null;
  let fresh: Record<string, any> = {};
  let leavesFrom = '';
  // staff and reporting managers: their own data on the device, reused while hr_my_stamps says it is unchanged
  let myStamps: Record<string, string> | null = null;
  let freshMine: Record<string, { stamp: string; rows: any }> = {};

  const replaceArray = (arr: any[], items: any[]) => { arr.splice(0, arr.length, ...items); };
  const replaceObject = (obj: Record<string, any>, next: Record<string, any>) => {
    Object.keys(obj).forEach(k => delete obj[k]);
    Object.assign(obj, next);
  };
  const takeSnapshot = (only?: string[]) => {
    for (const c of COLLECTIONS) {
      if (only && !only.includes(c.name)) continue;
      snapshot[c.name] = new Map(c.entries(data).filter(e => !e.key.startsWith(TEMP)).map(e => [e.key, comparable(e.row)]));
    }
  };

  function clear() {
    who = null;
    replaceArray(data.STAFF, []); replaceObject(data.ATTENDANCE, {}); replaceArray(data.TASKS, []); replaceArray(data.LEAVES, []); replaceArray(data.COMP_OFF, []);
    replaceArray(data.UNITS, []); replaceArray(data.DEPARTMENTS, []); replaceArray(data.DESIGNATIONS, []);
    replaceArray(data.SHIFT_MASTER, []); replaceArray(data.HOLIDAYS, []); replaceArray(data.TASK_TEMPLATES, []);
    replaceObject(data.ROSTER, {}); replaceObject(data.PAYROLL_SETTINGS, JSON.parse(JSON.stringify(DEFAULT_PAYROLL_SETTINGS)));
    data.PAYROLL.run = null; replaceObject(data.PAYROLL.payslips, {}); replaceArray(data.SUSPENDED_STAFF, []);
    takeSnapshot();
  }

  /** Before loading: which shared lists changed since this device last downloaded them (one call). */
  async function prepare(uid: string, user: HrWho, appVersion: string) {
    cacheId = cacheKey(uid, user.role, appVersion);
    cache = readCache(cacheId);
    fresh = {};
    freshMine = {};
    const personal = personalAllowed(user.role);
    [versions, myStamps] = await Promise.all([fetchVersions(), personal ? fetchMyStamps() : Promise.resolve(null)]);
  }
  async function fetchMyStamps(): Promise<Record<string, string> | null> {
    try {
      const { data: v, error } = await (db as any).rpc('hr_my_stamps');
      return error || !v ? null : v;
    } catch { return null; }
  }
  /** one kind of the person's own data: from the device while its server stamp is unchanged, else downloaded */
  async function mine<T>(kind: string, variant: string, load: () => Promise<T>): Promise<T> {
    if (!who || !personalAllowed(who.role) || !myStamps) return load();
    // a manager's team can change (someone moves to another manager): any staff-list change starts their copy afresh
    const team = who.role === 'manager' ? `~${(versions && versions['hr_staff']) || ''}` : '';
    const key = entryKey(kind, variant + team);
    const entry = cache && cache.mine ? cache.mine[key] : undefined;
    if (canReuse(entry, myStamps, kind)) return entry.rows as T;
    const stamp = stampOf(myStamps, kind); // taken before the download, so a later change always shows as new
    const rows = await load();
    freshMine[key] = { stamp, rows };
    return rows;
  }
  /** signing out: the person's own data leaves the device (the shared lists stay) */
  function forgetPersonal() {
    try {
      if (cacheId) {
        const c = readCache(cacheId);
        if (c && c.mine) { delete c.mine; localStorage.setItem(cacheId, JSON.stringify(c)); }
      }
    } catch { /* storage blocked */ }
    if (cache) delete cache.mine;
    myStamps = null; freshMine = {};
  }
  async function fetchVersions(): Promise<Record<string, string> | null> {
    try {
      const { data: v, error } = await db.rpc('hr_data_version_stamps');
      return error || !v ? null : v;
    } catch { return null; }
  }
  /** a shared list: from the device when unchanged on the server, otherwise downloaded */
  async function list(name: string, load: () => Promise<any>) {
    if (useCached(cache, versions, name)) return cache.lists[name];
    const rows = await load();
    fresh[name] = rows;
    return rows;
  }
  function saveCache() {
    if (!cacheId || !versions) return;
    const lists = { ...((cache && cache.lists) || {}) };
    for (const k of Object.keys(fresh)) lists[k] = fresh[k];
    let minePart = (cache && cache.mine) || undefined;
    if (who && personalAllowed(who.role) && Object.keys(freshMine).length) {
      minePart = mergePersonal(minePart, freshMine) || undefined;
      freshMine = {};
    }
    cache = { versions, lists, ...(minePart ? { mine: minePart } : {}) };
    writeCache(cacheId, cache);
  }

  async function loadSettings() {
    const row = await list('settings', async () => (await db.from('hr_settings').select('payroll').eq('id', 1).maybeSingle()).data || null);
    const merged = { ...JSON.parse(JSON.stringify(DEFAULT_PAYROLL_SETTINGS)), ...(row?.payroll || {}) };
    replaceObject(data.PAYROLL_SETTINGS, merged);
    return merged;
  }

  async function loadCycleRows(cycle: HrCycle) {
    // administrators read thousands of rows: three 1000-row pages at a time; everyone else has one page
    const pages = who?.role === 'admin' ? 3 : 1;
    // one day either side of the cycle: a night shift on the last day ends with an OUT punch on the
    // next morning (the first day of the next cycle), and that morning must not be read as a day
    // shift. Pay-cycle figures still count only the cycle's own days.
    const from = shiftDay(cycle.start, -1), to = shiftDay(cycle.end, 1);
    const [att, roster] = await Promise.all([
      mine('attendance', `${from}_${to}`, () => fetchAll(() => db.from('hr_attendance').select('*').gte('date', from).lte('date', to).order('emp_no').order('date'), pages)),
      mine('roster', `${from}_${to}`, () => fetchAll(() => db.from('hr_roster').select('*').gte('date', from).lte('date', to).order('emp_no').order('date'), pages)),
      ensureLeavesFrom(cycle),
    ]);
    const attendance: HrData['ATTENDANCE'] = {};
    for (const s of data.STAFF) attendance[s.empNo] = { primaryShift: s.shiftCode || null, records: [] };
    for (const r of att) {
      const rec: any = { date: r.date, status: r.status };
      if (r.in_time) rec.in = r.in_time;
      if (r.out_time) rec.out = r.out_time;
      if (r.perm_min != null) rec.permMin = r.perm_min;
      (attendance[r.emp_no] ||= { primaryShift: null, records: [] }).records.push(rec);
    }
    replaceObject(data.ATTENDANCE, attendance);
    const ros: Record<string, string> = {};
    roster.forEach(r => { ros[r.emp_no + '|' + r.date] = r.shift_code; });
    replaceObject(data.ROSTER, ros);
    takeSnapshot(['attendance', 'roster']);
    await loadPayroll(cycle);
    saveCache();
  }

  // ─────────────── Phase 2: finalized (locked) pay cycles ───────────────
  async function loadPayroll(cycle: HrCycle) {
    // Cycle totals are admin/manager only; staff learn finalized status from a narrow function.
    const manages = who?.role === 'admin' || who?.role === 'manager';
    const runQuery = () => manages
      ? db.from('hr_payroll_runs').select('*').eq('cycle_key', cycle.key).maybeSingle()
      : db.rpc('hr_payroll_run_status', { _cycle_key: cycle.key })
          .then((r: any) => ({ data: (Array.isArray(r.data) ? r.data[0] : r.data) || null }));
    const [{ data: run }, slips] = await mine('payroll', cycle.key, () => Promise.all([
      runQuery(),
      fetchAll(() => db.from('hr_payslips').select('emp_no, summary, rows').eq('cycle_key', cycle.key).order('emp_no')),
    ]).catch(() => [{ data: null }, []] as any));
    data.PAYROLL.run = run || null;
    const map: Record<string, any> = {};
    if (run) (slips || []).forEach((p: any) => { map[p.emp_no] = { summary: p.summary, rows: p.rows }; });
    replaceObject(data.PAYROLL.payslips, map);
  }

  /** Freezes every staff member's cycle result. `results` = [{emp, summary, rows}] computed live. */
  async function finalizeCycle(cycle: HrCycle, results: any[], byName: string) {
    const gross = results.reduce((s, r) => s + num(r.summary.grossPay), 0);
    const net = results.reduce((s, r) => s + num(r.summary.finalNet), 0);
    const { error: runErr } = await db.from('hr_payroll_runs').upsert({
      cycle_key: cycle.key, cycle_start: cycle.start, cycle_end: cycle.end, label: cycle.label,
      finalized_at: new Date().toISOString(), finalized_by: byName || '', staff_count: results.length,
      gross: Math.round(gross * 100) / 100, net: Math.round(net * 100) / 100,
      settings: data.PAYROLL_SETTINGS,
    }, { onConflict: 'cycle_key' });
    if (runErr) throw runErr;
    await db.from('hr_payslips').delete().eq('cycle_key', cycle.key);
    const rows = results.map(r => ({
      cycle_key: cycle.key, emp_no: r.emp.empNo, name: r.emp.name, unit_code: r.emp.unitCode || null,
      gross: num(r.summary.grossPay), lop_deduction: num(r.summary.totalDeduction), pf: num(r.summary.pfDeduction),
      esi: num(r.summary.esiDeduction), pt: num(r.summary.ptDeduction), other_deduction: num(r.summary.otherDeduction),
      ot_pay: num(r.summary.otPay), net: num(r.summary.finalNet), present_days: r.summary.presentDays || 0,
      late_days: r.summary.lateDays || 0,
      working_days: Math.max(0, (r.rows || []).length - (r.summary.woDays || 0) - (r.summary.holidayDays || 0)),
      summary: r.summary, rows: r.rows,
    }));
    for (let i = 0; i < rows.length; i += 200) {
      const { error } = await db.from('hr_payslips').insert(rows.slice(i, i + 200));
      if (error) throw error;
    }
    await loadPayroll(cycle);
  }

  async function reopenCycle(cycle: HrCycle) {
    const { error } = await db.from('hr_payroll_runs').delete().eq('cycle_key', cycle.key);
    if (error) throw error;
    await loadPayroll(cycle);
  }

  /** Month-on-month figures for the given cycles (oldest → newest). */
  async function loadTrends(cycles: HrCycle[]) {
    const keys = cycles.map(c => c.key);
    const [runs, slips] = await Promise.all([
      fetchAll(() => db.from('hr_payroll_runs').select('cycle_key, finalized_at, gross, net').in('cycle_key', keys)),
      fetchAll(() => db.from('hr_payslips').select('cycle_key, lop_deduction, pf, esi, pt, other_deduction, ot_pay, late_days').in('cycle_key', keys)),
    ]);
    // one call for every cycle (migration 0029); one call per cycle before that
    let stats: any[];
    const many = await db.rpc('hr_attendance_stats_many', { _ranges: cycles.map(c => ({ key: c.key, start: c.start, end: c.end })) });
    if (!many.error && Array.isArray(many.data)) {
      stats = cycles.map(c => many.data.find((r: any) => r.cycle_key === c.key) || null);
    } else {
      stats = await Promise.all(cycles.map(c =>
        db.rpc('hr_attendance_stats', { _start: c.start, _end: c.end }).then((r: any) => (Array.isArray(r.data) ? r.data[0] : r.data) || null)));
    }
    return cycles.map((c, i) => {
      const run = runs.find((r: any) => r.cycle_key === c.key) || null;
      const mine = slips.filter((p: any) => p.cycle_key === c.key);
      const sum = (k: string) => mine.reduce((s: number, p: any) => s + num(p[k]), 0);
      const st = stats[i];
      const working = num(st?.working);
      return {
        cycle: c,
        finalized: !!run,
        attendancePct: working ? Math.round(num(st?.present) / working * 100) : null,
        lateDays: run ? sum('late_days') : null,
        gross: run ? num(run.gross) : null,
        lop: run ? sum('lop_deduction') : null,
        statutory: run ? sum('pf') + sum('esi') + sum('pt') + sum('other_deduction') : null,
        otPay: run ? sum('ot_pay') : null,
        net: run ? num(run.net) : null,
      };
    });
  }

  async function loadAll(user: HrWho, cycle: HrCycle) {
    who = user;
    const manages = user.role === 'admin' || user.role === 'manager';
    // leave from the previous pay cycle onward, plus anything still pending (older cycles add theirs when opened)
    leavesFrom = previousCycleStart(cycle.start);
    const [units, depts, desgs, shifts, hols, tts, tasks, leaves] = await Promise.all([
      list('units', () => fetchAll(() => db.from('hr_units').select('*').order('sort_order').order('code'))),
      list('departments', () => fetchAll(() => db.from('hr_departments').select('*').order('sort_order').order('code'))),
      list('designations', () => fetchAll(() => db.from('hr_designations').select('*').order('sort_order').order('code'))),
      list('shifts', () => fetchAll(() => db.from('hr_shifts').select('*').order('sort_order').order('code'))),
      list('holidays', () => fetchAll(() => db.from('hr_holidays').select('*').order('date'))),
      list('templates', () => fetchAll(() => db.from('hr_task_templates').select('*').order('sort_order').order('id'))),
      mine('tasks', '', () => fetchAll(() => db.from('hr_tasks').select('*').order('id'))),
      mine('leaves', leavesFrom, () => fetchLeaves(leavesFrom)),
    ]);
    await loadCompOff();
    if (!fresh.settings && !useCached(cache, versions, 'settings')) await loadSettings(); // normally loaded already (pay-cycle start day)

    let staffRows: any[];
    if (user.role === 'admin') {
      staffRows = await fetchAll(() => db.from('hr_staff').select('*').eq('active', true).order('db_ref'));
      const off = await fetchAll(() => db.from('hr_staff').select('*').eq('active', false).order('db_ref')).catch(() => []);
      replaceArray(data.SUSPENDED_STAFF, off.map(staffFromRow));
    } else {
      // colleagues' names from the directory; full rows only where the database allows
      // (a manager: their reports and themselves; staff: their own row)
      const [dir, full] = await Promise.all([
        list('directory', () => fetchAll(() => db.from('hr_staff_directory').select('*').order('db_ref'))),
        mine('staff', '', () => manages
          ? fetchAll(() => db.from('hr_staff').select('*').eq('active', true).order('db_ref'))
          : fetchAll(() => db.from('hr_staff').select('*').eq('emp_no', user.empNo || ''))),
      ]);
      const own = new Map(full.map((r: any) => [r.emp_no, r]));
      staffRows = dir.map((r: any) => own.get(r.emp_no) || r);
      replaceArray(data.SUSPENDED_STAFF, []);
    }

    const off = (r: any) => r.active === false;
    replaceArray(data.UNITS, units.map((u: any) => ({ code: u.code, name: u.name, suspended: off(u) })));
    replaceArray(data.DEPARTMENTS, depts.map((u: any) => ({ code: u.code, name: u.name, suspended: off(u) })));
    replaceArray(data.DESIGNATIONS, desgs.map((u: any) => ({ code: u.code, name: u.name, suspended: off(u) })));
    replaceArray(data.SHIFT_MASTER, shifts.map(shiftFromRow));
    replaceArray(data.HOLIDAYS, hols.map((h: any) => ({ date: h.date, name: h.name, suspended: off(h) })));
    replaceArray(data.TASK_TEMPLATES, tts.map((t: any) => ({ id: t.id, title: t.title, description: t.description || '', suspended: off(t) })));
    replaceArray(data.TASKS, tasks.map(taskFromRow));
    replaceArray(data.LEAVES, leaves.map(leaveFromRow));
    replaceArray(data.STAFF, staffRows.map(staffFromRow));
    await loadWeeklyOffChanges();
    takeSnapshot();
    saveCache();
    await loadCycleRows(cycle);
  }

  /** comp-off days earned (RLS: administrators all, managers their staff, staff their own); expired ones older than a year are not needed */
  async function loadCompOff() {
    const since = new Date(Date.now() - 365 * 86400000).toISOString().slice(0, 10);
    const rows = await mine('compoff', '', () => fetchAll(() => db.from('hr_comp_off').select('*').gte('expires_on', since).order('earned_on')).catch(() => []));
    replaceArray(data.COMP_OFF, rows.map(compOffFromRow));
  }
  async function addCompOff(rec: { empNo: string; earnedOn: string; kind: string; days: number; reason: string; expiresOn: string; createdBy: string }) {
    const { data: row, error } = await db.from('hr_comp_off').insert({
      emp_no: rec.empNo, earned_on: rec.earnedOn, kind: rec.kind, days: rec.days, reason: rec.reason || '',
      expires_on: rec.expiresOn, created_by: rec.createdBy || null,
    }).select('*').single();
    if (error) throw new Error(/hr_comp_off_once/.test(error.message) ? 'Comp-off was already given for that day.' : error.message);
    const c = compOffFromRow(row);
    data.COMP_OFF.push(c);
    return c;
  }
  async function removeCompOff(id: number) {
    const { error } = await db.from('hr_comp_off').delete().eq('id', id);
    if (error) throw error;
    replaceArray(data.COMP_OFF, data.COMP_OFF.filter((c: any) => c.id !== id));
  }

  function fetchLeaves(from: string, before?: string) {
    return fetchAll(() => {
      let q = db.from('hr_leaves').select('*');
      q = before ? q.gte('date', from).lt('date', before) : q.or(`date.gte.${from},status.eq.Pending`);
      return q.order('id');
    });
  }
  /** opening an older pay cycle: add its leave (and the cycle before it) to what is loaded */
  async function ensureLeavesFrom(cycle: HrCycle) {
    const want = previousCycleStart(cycle.start);
    if (!leavesFrom || want >= leavesFrom) return;
    const rows = await fetchLeaves(want, leavesFrom);
    const have = new Set(data.LEAVES.map((l: any) => String(l.id)));
    const add = rows.map(leaveFromRow).filter((l: any) => !have.has(String(l.id)));
    data.LEAVES.push(...add);
    const snap = snapshot['leaves'] || new Map<string, string>();
    const col = COLLECTIONS.find(c => c.name === 'leaves')!;
    col.entries({ ...data, LEAVES: add } as HrData).forEach(e => snap.set(e.key, comparable(e.row)));
    snapshot['leaves'] = snap;
    leavesFrom = want;
  }

  /**
   * Back in the app after a while: refresh the day-to-day data (attendance, shift plan, leave,
   * tasks, weekly offs) — and everything only when a shared list changed. Skipped with unsaved edits.
   */
  async function refreshLive(cycle: HrCycle): Promise<boolean> {
    if (!who || hasPendingChanges()) return false;
    const before = versions;
    const [now, stampsNow] = await Promise.all([fetchVersions(), personalAllowed(who.role) ? fetchMyStamps() : Promise.resolve(null)]);
    myStamps = stampsNow;
    if (listsChanged(before, now)) {
      versions = now; fresh = {};
      await loadAll(who, cycle);
      return true;
    }
    const lf = leavesFrom || previousCycleStart(cycle.start);
    const [tasks, leaves] = await Promise.all([
      mine('tasks', '', () => fetchAll(() => db.from('hr_tasks').select('*').order('id'))),
      mine('leaves', lf, () => fetchLeaves(lf)),
    ]);
    if (hasPendingChanges()) return false; // an edit started while loading: keep it, try next time
    replaceArray(data.TASKS, tasks.map(taskFromRow));
    replaceArray(data.LEAVES, leaves.map(leaveFromRow));
    takeSnapshot(['tasks', 'leaves']);
    await loadCompOff();
    await loadWeeklyOffChanges();
    await loadCycleRows(cycle);
    return true;
  }

  function tempId(prefix: string) {
    tempSeq += 1;
    return `${TEMP}${prefix}${tempSeq}`;
  }

  /** Writes every difference between memory and the last snapshot. Returns true if ids changed. */
  async function syncOnce(): Promise<{ idsChanged: boolean }> {
    let idsChanged = false;
    const errors: string[] = [];
    for (const c of COLLECTIONS) {
      const entries = c.entries(data);
      const before = snapshot[c.name] || new Map<string, string>();
      const seen = new Set<string>();
      const changed: Entry[] = [];
      const added: Entry[] = [];
      for (const e of entries) {
        seen.add(e.key);
        if (e.key.startsWith(TEMP)) { added.push(e); continue; }
        const prev = before.get(e.key);
        if (prev === undefined) added.push(e);
        else if (prev !== comparable(e.row)) changed.push(e);
      }
      const removed = [...before.keys()].filter(k => !seen.has(k));
      if (!changed.length && !added.length && !removed.length) continue;

      // The snapshot records exactly what reached the database (rows as captured above, before any
      // await): an edit made while this save runs stays pending, and a half-finished batch of
      // inserts is not repeated on the next save.
      const saved = new Map(before);
      try {
        if (c.mode === 'upsert') {
          const written = [...added, ...changed];
          for (let i = 0; i < written.length; i += 500) {
            const batch = written.slice(i, i + 500);
            const { error } = await db.from(c.table).upsert(batch.map(e => e.row), { onConflict: c.pk.join(',') });
            if (error) throw error;
            batch.forEach(e => { if (!e.key.startsWith(TEMP)) saved.set(e.key, comparable(e.row)); });
          }
          for (const key of removed) {
            const parts = key.split('|');
            let q = c.softDelete
              ? db.from(c.table).update({ active: false, updated_at: new Date().toISOString() })
              : db.from(c.table).delete();
            c.pk.forEach((col, i) => { q = q.eq(col, c.pk.length > 1 ? parts[i] : key); });
            const { error } = await q;
            if (error) throw error;
            saved.delete(key);
          }
          if (c.name === 'staff') {
            for (const e of added) {
              const pw = e.obj?.password;
              if (pw) loginsPending.set(e.key, pw);
              if (e.obj) delete e.obj.password;
            }
          }
        } else {
          for (const e of added) {
            const { data: ins, error } = await db.from(c.table).insert(e.row).select('id').single();
            if (error) throw error;
            if (e.obj && ins?.id) { e.obj.id = ins.id; idsChanged = true; }
            if (ins?.id) saved.set(String(ins.id), comparable(e.row));
          }
          for (const e of changed) {
            const { error } = await db.from(c.table).update(e.row).eq('id', e.key);
            if (error) throw error;
            saved.set(e.key, comparable(e.row));
          }
          for (const key of removed) {
            const { error } = await db.from(c.table).delete().eq('id', key);
            if (error) throw error;
            saved.delete(key);
          }
        }
      } catch (err: any) {
        errors.push(`${c.name}: ${err?.message || err}`);
      }
      snapshot[c.name] = saved;
    }
    // sign-in accounts for staff added in Staff Master
    for (const [empNo, pw] of [...loginsPending]) {
      const r: any = await manageLogin({ action: 'ensure', emp_no: empNo, password: pw });
      if (r?.error) errors.push(`login for ${empNo}: ${r.error}`); else loginsPending.delete(empNo);
    }
    if (errors.length) throw new Error(errors.join(' · '));
    return { idsChanged };
  }

  async function sync(): Promise<{ idsChanged: boolean }> {
    if (!who) return { idsChanged: false };
    if (syncing) { again = true; return { idsChanged: false }; }
    syncing = true;
    let idsChanged = false;
    try {
      do {
        again = false;
        const r = await syncOnce();
        idsChanged = idsChanged || r.idsChanged;
      } while (again);
    } finally {
      syncing = false;
    }
    return { idsChanged };
  }

  /** When each planned cell last changed (shift plan import: conflict check) — "<emp>|<date>" → ISO. */
  async function rosterMeta(start: string, end: string): Promise<Record<string, string>> {
    const rows = await fetchAll(() => db.from('hr_roster').select('emp_no, date, shift_code, updated_at')
      .gte('date', start).lte('date', end).order('emp_no').order('date'));
    const out: Record<string, string> = {};
    rows.forEach((r: { emp_no: string; date: string; updated_at?: string }) => { if (r.updated_at) out[r.emp_no + '|' + r.date] = r.updated_at; });
    return out;
  }

  /**
   * Saves a shift plan import straight to hr_roster: `clear` removes the override (back to the
   * Staff Master default), otherwise the shift is set. Memory and the sync snapshot follow, so
   * the regular save does not repeat it. Returns the cells the database refused.
   */
  async function applyRosterPlan(changes: { empNo: string; date: string; to: string; clear?: boolean }[]) {
    const failed: { empNo: string; date: string; message: string }[] = [];
    const done: typeof changes = [];
    const sets = changes.filter(c => !c.clear);
    const clears = changes.filter(c => c.clear);
    const setRow = (c: typeof changes[number]) => ({ emp_no: c.empNo, date: c.date, shift_code: c.to });
    for (let i = 0; i < sets.length; i += 500) {
      const batch = sets.slice(i, i + 500);
      const { error } = await db.from('hr_roster').upsert(batch.map(setRow), { onConflict: 'emp_no,date' });
      if (!error) { done.push(...batch); continue; }
      for (const c of batch) {
        const { error: e1 } = await db.from('hr_roster').upsert(setRow(c), { onConflict: 'emp_no,date' });
        if (e1) failed.push({ empNo: c.empNo, date: c.date, message: e1.message }); else done.push(c);
      }
    }
    const byEmp = new Map<string, string[]>();
    clears.forEach(c => byEmp.set(c.empNo, [...(byEmp.get(c.empNo) || []), c.date]));
    for (const [emp, dates] of byEmp) {
      const { error } = await db.from('hr_roster').delete().eq('emp_no', emp).in('date', dates);
      if (error) dates.forEach(d => failed.push({ empNo: emp, date: d, message: error.message }));
      else done.push(...clears.filter(c => c.empNo === emp));
    }
    const snap = snapshot['roster'] || new Map<string, string>();
    for (const c of done) {
      const key = c.empNo + '|' + c.date;
      if (c.clear) { delete data.ROSTER[key]; snap.delete(key); }
      else { data.ROSTER[key] = c.to; snap.set(key, comparable({ emp_no: c.empNo, date: c.date, shift_code: c.to })); }
    }
    snapshot['roster'] = snap;
    return { saved: done.length, failed };
  }

  /**
   * Writes one attendance day straight to hr_attendance (withdrawing an approved CL puts the day
   * back): `rec` null deletes it. Works for any date, loaded or not; memory and the sync snapshot follow.
   */
  async function setAttendanceDay(empNo: string, date: string, rec: { status: string; in?: string; out?: string; permMin?: number } | null) {
    const key = empNo + '|' + date;
    if (rec) {
      const row = attToRow(empNo, { date, ...rec });
      const { error } = await db.from('hr_attendance').upsert(row, { onConflict: 'emp_no,date' });
      if (error) throw error;
      snapshot['attendance']?.set(key, comparable(row));
    } else {
      const { error } = await db.from('hr_attendance').delete().eq('emp_no', empNo).eq('date', date);
      if (error) throw error;
      snapshot['attendance']?.delete(key);
    }
    const att = data.ATTENDANCE[empNo];
    if (att) {
      const i = att.records.findIndex(r => r.date === date);
      if (i >= 0) att.records.splice(i, 1);
      if (rec) { att.records.push({ date, ...rec }); att.records.sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0)); }
    }
  }

  /** Weekly-off changes with an effective date → staff.weeklyOffHistory [{ from, days }] (sorted). */
  async function loadWeeklyOffChanges() {
    let rows: { emp_no: string; effective_from: string; days: string }[] = [];
    try {
      rows = await mine('weeklyoff', '', () => fetchAll(() => db.from('hr_weekly_off').select('emp_no, effective_from, days').order('emp_no').order('effective_from')));
    } catch { rows = []; } // before migration 0024: Staff Master weekly offs only
    const by = new Map<string, { from: string; days: string }[]>();
    rows.forEach(r => { const l = by.get(r.emp_no) || []; l.push({ from: r.effective_from, days: r.days || '' }); by.set(r.emp_no, l); });
    data.STAFF.forEach((st: any) => { st.weeklyOffHistory = by.get(st.empNo) || []; });
  }

  /** Changes a staff member's weekly off from a date onward (earlier days keep the old one). */
  async function setWeeklyOff(empNo: string, days: string, from: string) {
    const { error } = await db.from('hr_weekly_off').upsert({ emp_no: empNo, effective_from: from, days }, { onConflict: 'emp_no,effective_from' });
    if (error) throw error;
    const st: any = data.STAFF.find((x: any) => x.empNo === empNo);
    if (st) st.weeklyOffHistory = [...(st.weeklyOffHistory || []).filter((h: any) => h.from !== from), { from, days }].sort((a, b) => (a.from < b.from ? -1 : 1));
  }

  /** Removes a scheduled weekly-off change. */
  async function removeWeeklyOff(empNo: string, from: string) {
    const { error } = await db.from('hr_weekly_off').delete().eq('emp_no', empNo).eq('effective_from', from);
    if (error) throw error;
    const st: any = data.STAFF.find((x: any) => x.empNo === empNo);
    if (st) st.weeklyOffHistory = (st.weeklyOffHistory || []).filter((h: any) => h.from !== from);
  }

  /** Records one attendance import: which unit's file (null = mixed) and the dates it covered. */
  async function logImport(entry: { unit: string | null; from: string; to: string; staff: number; records: number; by: string }) {
    const { error } = await db.from('hr_import_log').insert({
      unit_code: entry.unit, date_from: entry.from, date_to: entry.to,
      staff_count: entry.staff, record_count: entry.records, imported_by: entry.by || null,
    });
    if (error) throw error;
  }

  /** Imports that cover any day between from and to → [{ unit, from, to }] */
  async function importLog(from: string, to: string) {
    const rows = await fetchAll(() => db.from('hr_import_log').select('unit_code, date_from, date_to')
      .lte('date_from', to).gte('date_to', from).order('id'));
    return rows.map((r: { unit_code: string | null; date_from: string; date_to: string }) => ({ unit: r.unit_code, from: r.date_from, to: r.date_to }));
  }

  /** The bell in the admin header: notifications sent to the signed-in administrator (RLS: own only) */
  async function loadNotifications() {
    const rows = await mine('notifications', '', () => fetchAll(() => db.from('hr_notifications').select('id,title,message,steps,items,screen,created_by,created_at,read_at,done_at,done_by,files').order('created_at', { ascending: false }).order('id', { ascending: false })));
    saveCache();
    return rows.map((r: any) => ({
      id: r.id, title: r.title, message: r.message || '', steps: r.steps || [], items: r.items || [],
      screen: r.screen || '', createdBy: r.created_by || '', createdAt: r.created_at,
      readAt: r.read_at || null, doneAt: r.done_at || null, doneBy: r.done_by || '',
      files: Array.isArray(r.files) ? r.files : [],
    }));
  }
  /** records one use of a report (administrators and reporting managers, as themselves — RLS); never blocks the screen */
  async function logReportUse(u: { report: string; action: 'open' | 'download'; userName: string; role: string; cycleKey: string; scope: string; staffCount: number; fileName?: string }) {
    try {
      await (db as any).from('hr_report_usage').insert({
        report: u.report, action: u.action, user_name: u.userName || null, role: u.role || null, cycle_key: u.cycleKey || null,
        scope: u.scope || null, staff_count: u.staffCount ?? null, file_name: u.fileName || null,
      });
    } catch { /* before migration 0040, or offline: the report still works */ }
  }
  /** records a screen being opened (once per app load per screen per day — the caller dedupes); never blocks */
  async function logScreen(screen: string) {
    try { await (db as any).rpc('hr_log_screen', { _screen: screen }); } catch { /* before migration 0041 or offline */ }
  }
  /** Login & usage report (administrators only): accounts, sign-ins and screens between two dates (India days) */
  async function loginReport(from: string, to: string) {
    const { data: r, error } = await (db as any).rpc('hr_login_report', { _from: from, _to: to });
    if (error) throw error;
    return r || { people: [], logins: [], screens: [] };
  }
  /** who used a report (administrators only — RLS), newest first */
  async function reportUsage(report: string) {
    const rows = await fetchAll(() => (db as any).from('hr_report_usage').select('action, user_email, user_name, role, cycle_key, scope, staff_count, file_name, used_at')
      .eq('report', report).order('used_at', { ascending: false })).catch(() => []);
    return rows.map((r: any) => ({ action: r.action, email: r.user_email, name: r.user_name || r.user_email, role: r.role || '', cycleKey: r.cycle_key || '',
      scope: r.scope || '', staffCount: r.staff_count, fileName: r.file_name || '', at: r.used_at }));
  }
  /** send a notification to staff (administrators: anyone; reporting managers: their own team — RLS) */
  async function sendNotifications(list: { empNo: string; title: string; message: string; steps: string[]; createdBy: string }[]) {
    const rows = list.map(n => ({
      recipient_email: `${String(n.empNo).trim().toLowerCase().replace(/[^a-z0-9._-]/g, '')}@staff.westmed.local`,
      title: n.title, message: n.message || '', steps: n.steps || [], items: [], screen: null, created_by: n.createdBy || null,
    }));
    const { error } = await db.from('hr_notifications').insert(rows);
    if (error) throw error;
    return rows.length;
  }
  /** an attached file's contents (base64), read only when it is downloaded */
  async function notificationFile(id: number, index: number): Promise<string> {
    const { data, error } = await db.from('hr_notifications').select('file_data').eq('id', id).maybeSingle();
    if (error) throw error;
    const list = (data && Array.isArray(data.file_data)) ? data.file_data : [];
    if (typeof list[index] !== 'string') throw new Error('File not found');
    return list[index];
  }
  /** read: opened from the bell; done: true = marked done, false = opened again */
  async function updateNotification(id: number, change: { read?: boolean; done?: boolean; by?: string }) {
    const patch: Record<string, unknown> = {};
    const now = new Date().toISOString();
    if (change.read) patch.read_at = now;
    if (change.done === true) { patch.done_at = now; patch.done_by = change.by || null; }
    if (change.done === false) { patch.done_at = null; patch.done_by = null; }
    if (!Object.keys(patch).length) return;
    const { error } = await db.from('hr_notifications').update(patch).eq('id', id);
    if (error) throw error;
  }

  /** Is the pay cycle containing this date finalized? */
  async function cycleFinalized(date: string): Promise<boolean> {
    const { data: locked, error } = await db.rpc('hr_cycle_locked', { _date: date });
    if (error) throw error;
    return !!locked;
  }

  function hasPendingChanges(): boolean {
    return COLLECTIONS.some(c => {
      const before = snapshot[c.name] || new Map();
      const entries = c.entries(data);
      if (entries.length !== before.size) return true;
      return entries.some(e => e.key.startsWith(TEMP) || before.get(e.key) !== comparable(e.row));
    });
  }

  return {
    data, clear, prepare, forgetPersonal, loadAll, loadCycleRows, loadSettings, refreshLive, sync, tempId, hasPendingChanges,
    finalizeCycle, reopenCycle, loadTrends, rosterMeta, applyRosterPlan, setAttendanceDay, cycleFinalized, logImport, importLog, setWeeklyOff, removeWeeklyOff, loadNotifications, logReportUse, reportUsage, logScreen, loginReport, updateNotification, notificationFile, sendNotifications, addCompOff, removeCompOff, get who() { return who; },
  };
}

export async function latestAttendanceDate(): Promise<string | null> {
  const { data } = await db.rpc('hr_latest_attendance_date');
  return data || null;
}

/** Stored attendance for these staff between two dates — the attendance import merges with it,
 *  so a second unit's file (or a re-import) never erases punches already saved. */
export async function fetchAttendanceRange(codes: string[], start: string, end: string) {
  const out: any[] = [];
  for (let i = 0; i < codes.length; i += 100) {
    const chunk = codes.slice(i, i + 100);
    out.push(...await fetchAll(() => db.from('hr_attendance').select('*').in('emp_no', chunk)
      .gte('date', start).lte('date', end).order('emp_no').order('date')));
  }
  return out.map((r: any) => {
    const rec: any = { empNo: r.emp_no, date: r.date, status: r.status };
    if (r.in_time) rec.in = r.in_time;
    if (r.out_time) rec.out = r.out_time;
    if (r.perm_min != null) rec.permMin = r.perm_min;
    return rec;
  });
}
