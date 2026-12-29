/** WestMed Payroll System — shared types for the ported HRMS prototype. */

/** Who is signed in (from the hr_whoami RPC). */
export interface HrWho {
  role: 'admin' | 'manager' | 'staff';
  empNo: string | null;
  name: string;
  /** must choose a new password before seeing any data (default password = staff code, or set by an administrator) */
  mustChange: boolean;
}

/** Result of an auth action: nothing on success, `{ error }` on failure. */
export type HrResult = { error?: string } | void | undefined;

export interface HrCycle {
  key: string;      // 'YYYY-MM' of the month the cycle ends in
  label: string;    // '25 Aug 2026 - 24 Sep 2026'
  start: string;    // ISO, inclusive
  end: string;      // ISO, inclusive
  dates: string[];
  /** cycle has ended (prototype per-day rule: gross ÷ days on record) */
  complete: boolean;
}

/** The prototype's in-memory collections, loaded from / saved to the hr_* tables. */
export interface HrData {
  STAFF: any[];
  ATTENDANCE: Record<string, { primaryShift: string | null; records: any[] }>;
  TASKS: any[];
  LEAVES: any[];
  UNITS: { code: string; name: string; suspended?: boolean }[];
  DEPARTMENTS: { code: string; name: string; suspended?: boolean }[];
  DESIGNATIONS: { code: string; name: string; suspended?: boolean }[];
  SHIFT_MASTER: any[];
  PAYROLL_SETTINGS: any;
  HOLIDAYS: { date: string; name: string; suspended?: boolean }[];
  TASK_TEMPLATES: { id: string; title: string; description: string; suspended?: boolean }[];
  ROSTER: Record<string, string>;
  /** Phase 2: finalized (locked) cycle and its frozen payslips, keyed by emp_no */
  PAYROLL: { run: any | null; payslips: Record<string, { summary: any; rows: any[] }> };
  /** staff suspended in Staff Master (active = false) — shown there with Reactivate */
  SUSPENDED_STAFF: any[];
  /** comp-off days earned (hr_comp_off) */
  COMP_OFF: any[];
}

/** One cycle in the month-on-month trend (null = not finalized / no data). */
export interface HrTrend {
  cycle: HrCycle;
  finalized: boolean;
  attendancePct: number | null;
  lateDays: number | null;
  gross: number | null;
  lop: number | null;
  statutory: number | null;
  otPay: number | null;
  net: number | null;
}

export interface HrAuth {
  staffSignIn(code: string, password: string): Promise<HrResult>;
  adminSignIn(username: string, password: string): Promise<HrResult>;
  signOut(): Promise<void>;
  changePassword(isStaffAccount: boolean, current: string, next: string): Promise<HrResult>;
}

/** What the React host hands to the ported prototype (read live — cycle/cycles are getters). */
export interface HrEnv {
  data: HrData;
  auth: HrAuth;
  orgName: string;
  tempId(prefix: string): string;
  readonly cycle: HrCycle;
  readonly cycles: HrCycle[];
  setCycle(key: string): void;
  scheduleSync(): void;
  ensureAllLogins(): Promise<any>;
  setStaffPassword(empNo: string, password: string): Promise<any>;
  /** Phase 2 */
  finalizeCycle(results: any[], byName: string): Promise<void>;
  reopenCycle(): Promise<void>;
  trends(count: number): Promise<HrTrend[]>;
  excelToCsv(file: File): Promise<string>;
  /** save an attendance import, then reload the selected cycle */
  afterImport(): Promise<void>;
  /** stored attendance for these staff between two dates (the import merges with it) */
  existingAttendance(codes: string[], start: string, end: string): Promise<{ empNo: string; date: string; status: string; in?: string; out?: string }[]>;
  /** shift plan import: when each planned cell last changed ("<empNo>|<date>" → ISO time) */
  rosterMeta(start: string, end: string): Promise<Record<string, string>>;
  /** shift plan import: save the confirmed changes (clear = back to the Staff Master default) */
  applyRosterPlan(changes: { empNo: string; date: string; to: string; clear?: boolean }[]): Promise<{ saved: number; failed: { empNo: string; date: string; message: string }[] }>;
  /** write one attendance day now (null = delete) — withdrawing an approved CL puts the day back */
  setAttendanceDay(empNo: string, date: string, rec: { status: string; in?: string; out?: string; permMin?: number } | null): Promise<void>;
  /** is the pay cycle containing this date finalized? */
  cycleFinalized(date: string): Promise<boolean>;
  /** multi-unit check: record an attendance import (unit null = the file mixes units) */
  logImport(entry: { unit: string | null; from: string; to: string; staff: number; records: number; by: string }): Promise<void>;
  /** multi-unit check: imports covering any day between from and to */
  importLog(from: string, to: string): Promise<{ unit: string | null; from: string; to: string }[]>;
  /** weekly off from a date onward (reporting manager: own staff, today or later; admin: any date) */
  setWeeklyOff(empNo: string, days: string, from: string): Promise<void>;
  removeWeeklyOff(empNo: string, from: string): Promise<void>;
  /** the bell in the admin header: notifications for the signed-in administrator */
  notifications(): Promise<HrNotification[]>;
  updateNotification(id: number, change: { read?: boolean; done?: boolean; by?: string }): Promise<void>;
  /** send a notification to staff (administrators: anyone; reporting managers: their own team) — returns how many were sent */
  sendNotifications(list: { empNo: string; title: string; message: string; steps: string[]; createdBy: string }[]): Promise<number>;
  /** records one use of a report (open / download) */
  logReportUse(u: { report: string; action: 'open' | 'download'; userName: string; role: string; cycleKey: string; scope: string; staffCount: number; fileName?: string }): Promise<void>;
  /** who used a report (administrators only), newest first */
  reportUsage(report: string): Promise<{ action: string; email: string; name: string; role: string; cycleKey: string; scope: string; staffCount: number | null; fileName: string; at: string }[]>;
  /** records a screen being opened (usage report) */
  logScreen(screen: string): Promise<void>;
  /** Login & usage report (administrators only) */
  loginReport(from: string, to: string): Promise<{ people: any[]; logins: any[]; screens: any[] }>;
  /** an attached file's contents (base64) */
  notificationFile(id: number, index: number): Promise<string>;
  /** comp-off days earned: add (administrator / reporting manager) and remove */
  addCompOff(rec: { empNo: string; earnedOn: string; kind: string; days: number; reason: string; expiresOn: string; createdBy: string }): Promise<any>;
  removeCompOff(id: number): Promise<void>;
  /** running app version and when it was released (package.json, stamped at build time) */
  build: { version: string; releasedAt: string };
}

/** Handle returned by mountHrms(). */
export interface HrController {
  applySession(who: HrWho | null, fresh: boolean): void;
  rerender(): void;
  takeover(): void;
  setSyncStatus(text: string, isError?: boolean): void;
  destroy(): void;
}

export interface HrNotification {
  id: number;
  title: string;
  message: string;
  steps: string[];
  items: { code: string; name: string; detail: string }[];
  screen: string;
  createdBy: string;
  createdAt: string;
  readAt: string | null;
  doneAt: string | null;
  doneBy: string;
  /** files to download (contents fetched by notificationFile) */
  files: { name: string; type?: string; size?: number; url?: string }[];
}
