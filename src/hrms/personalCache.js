/**
 * Fewer server calls for staff and reporting managers (pure; tests in personalCache.test.js).
 *
 * Each person's own data — their staff record (a manager: also their team's), attendance, shift plan, leave,
 * tasks, comp-off, weekly-off changes, notifications and the finalized payroll — is kept on their device with
 * the server's "last changed" stamp for it (hr_my_stamps, migration 0039: one small call). When the app opens,
 * or comes back after a while, only the kinds whose stamp moved are downloaded again.
 *
 * Administrators load everything as before (their data is too large for the device store). The copy is kept
 * per account and app version (with the shared lists, listCache.js) and is removed when the person signs out.
 */
export const PERSONAL_KINDS = ['staff', 'attendance', 'roster', 'leaves', 'tasks', 'compoff', 'weeklyoff', 'notifications', 'payroll'];
const MAX_ENTRIES_PER_KIND = 3;        // e.g. the running and the previous pay cycle, plus one more
export const MAX_DEVICE_BYTES = 2_000_000;

/** is the device copy used for this account? */
export function personalAllowed(role) { return role === 'staff' || role === 'manager'; }

/** "kind" or "kind@variant" (a pay cycle, the leave start date …) */
export function entryKey(kind, variant) { return variant ? `${kind}@${variant}` : kind; }

/** the server stamp of a kind ('none' = this account has no such data at all yet) */
export function stampOf(stamps, kind) { return (stamps && stamps[kind]) || 'none'; }

/** may this device entry be used instead of downloading? only when its stamp is the server's current one */
export function canReuse(entry, stamps, kind) {
  return !!(stamps && entry && entry.rows !== undefined && entry.stamp === stampOf(stamps, kind));
}

/**
 * Merge fresh downloads into the device copy and keep it small: at most a few variants per kind (newest
 * first). → the new copy, or null when it would not fit the device budget (then nothing personal is kept).
 */
export function mergePersonal(current, fresh, now = Date.now()) {
  const out = { ...(current || {}) };
  for (const [k, v] of Object.entries(fresh || {})) out[k] = { ...v, at: now };
  const byKind = {};
  for (const k of Object.keys(out)) (byKind[k.split('@')[0]] ||= []).push(k);
  for (const keys of Object.values(byKind)) {
    keys.sort((a, b) => (out[b].at || 0) - (out[a].at || 0));
    keys.slice(MAX_ENTRIES_PER_KIND).forEach(k => { delete out[k]; });
  }
  return JSON.stringify(out).length > MAX_DEVICE_BYTES ? null : out;
}
