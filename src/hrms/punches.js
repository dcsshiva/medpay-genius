/**
 * Re-reads biometric punches before attendance is counted (pure; see punches.test.js).
 *
 * The device pairs the first and last punch of each CALENDAR day, so a night shift
 * (IN ~20:00, OUT ~08:00 next morning) arrives as:
 *   night 1 starts   →  "A  20:09 –"        (lone evening punch, marked Absent)
 *   following days   →  "P  08:27 – 20:09"  (this morning's OUT of last night + tonight's IN)
 *   after last night →  "A  08:30 –"        (lone morning OUT)
 * and any day with only an IN punch is marked Absent.
 *
 * Rules (per staff member, records in date order):
 *  1. A lone evening punch (IN ≥ 17:00, no OUT) starts a night shift on that date: Present,
 *     IN = that punch, whatever the device status (A / P / WO).
 *  2. While a night is open, the next calendar day's first punch at or before 11:00 is that
 *     night's OUT — unless that day also has a daytime OUT (then it's an ordinary day).
 *     If that day's remaining punch is in the evening (≥ 17:00) it starts the next night.
 *     If nothing remains, the day is "off after night duty" (no deduction), unless the device
 *     recorded leave / holiday for it.
 *  3. Otherwise a day marked Absent that has an IN punch but no OUT is counted Present
 *     ("missing OUT punch").
 * Records keep every original field; changed ones get `punchNote`, and night shifts `night: true`.
 */
export const EVENING_MIN = 17 * 60;
export const MORNING_MAX_MIN = 11 * 60;

const toMin = (t) => {
  if (!t) return null;
  const [h, m] = String(t).split(':').map(Number);
  return Number.isFinite(h) ? h * 60 + (Number.isFinite(m) ? m : 0) : null;
};
const nextDay = (iso) => {
  const [y, m, d] = iso.split('-').map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d + 1));
  return dt.toISOString().slice(0, 10);
};

export const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
const weekdayOf = (iso) => {
  const [y, m, d] = iso.split('-').map(Number);
  return WEEKDAYS[new Date(Date.UTC(y, m - 1, d)).getUTCDay()];
};

/**
 * normalizePunches(records, { weeklyOff }) — weeklyOff is the staff member's weekly-off day(s)
 * from Staff Master ('Wed', 'Sat,Sun', or '' = not set). When set, it replaces the device's
 * weekly offs (the export only ever marks Sat/Sun):
 *  4. on a weekly-off day, a day the device marked Absent with no punch is a weekly off;
 *  5. on any other day, a device weekly off is Absent when there's no punch, Present when there is.
 * Off-after-night days, leave and holidays are left alone.
 */
/*
 * opts.plan — the Shift Planner for this staff member ({ date: shiftCode }, 'WO' = planned day off).
 * A planned date decides on its own, before the weekly-off rules:
 *  6. planned 'WO': a day marked Absent with no punch is a weekly off;
 *  7. planned shift: a device weekly off is Present when punched, Absent when not.
 */
export const PLANNED_OFF = 'WO';
/*
 * Weekly off with effective dates: opts.weeklyOff is the Staff Master day(s), used from the start;
 * opts.weeklyOffHistory = [{ from: 'YYYY-MM-DD', days: 'Wed' }] are changes (set by the reporting
 * manager or an administrator in the Shift Planner) that apply from their date onward, so days
 * before a change keep the old weekly off.
 */
export function weeklyOffOn(base, history, date) {
  let days = base || '';
  let at = '';
  for (const h of history || []) if (h.from <= date && h.from >= at) { at = h.from; days = h.days || ''; }
  return days;
}
const offSet = (days) => new Set(String(days || '').split(',').map(s => s.trim()).filter(d => WEEKDAYS.includes(d)));

/*
 * Who can start a night shift with a lone evening punch (opts.nightShifts / opts.dayOnly, from
 * shiftContext): when the Shift Planner has a day shift for that date, or nothing is planned and the
 * staff member is on a General Shift, a lone evening punch is the OUT of a day whose IN punch is
 * missing — not a night shift (that misreading turned the next morning into "off after night duty").
 * Without opts.nightShifts every lone evening punch may start a night shift (the original rule).
 */
/*
 * Long overnight shifts (double shifts such as MS + NS 08:00 → 08:00, AS + NS 13:00 → 08:00 or NS + MS 20:00 → 15:00): a shift
 * whose end is not after its start crosses midnight. When the Shift Planner has one for a date:
 *  - a lone punch from 3 hours before its start (even before 17:00) starts that night;
 *  - the next day's first punch closes it up to 2 hours after the shift's end (at least 11:00,
 *    at most 16:59), instead of only up to 11:00.
 * opts.overnight = { shiftCode: { startMin, closeMin } } (from shiftContext).
 */
export function overnightInfo(shift) {
  const st = toMin(shift && shift.start), en = toMin(shift && shift.end);
  if (st === null || en === null || en > st) return null;
  return { startMin: st, closeMin: Math.min(EVENING_MIN - 1, Math.max(MORNING_MAX_MIN, en + 120)) };
}
export function shiftContext(staffMember, shifts) {
  const list = shifts || [];
  const overnight = {};
  list.forEach(s => { const o = overnightInfo(s); if (o) overnight[s.code] = o; });
  const nightShifts = list.filter(s => (toMin(s.start) !== null && toMin(s.start) >= EVENING_MIN) || overnight[s.code]).map(s => s.code);
  const own = list.find(s => staffMember && s.code === staffMember.shiftCode);
  return { nightShifts, overnight, dayOnly: !!own && /general/i.test(own.name || ''), ownNight: !!own && nightShifts.includes(own.code) };
}
/* a night shift is planned for this date: the Shift Planner says so, or nothing is planned and the Staff Master
   shift is a night shift. Stricter than nightAllowed — used to re-read a "morning + evening" day as
   last night's OUT + tonight's IN when nights run back to back (no lone evening punch starts the run). */
function nightPlanned(opts, date) {
  if (!opts.nightShifts) return false;
  const planned = (opts.plan || {})[date];
  if (planned) return planned !== PLANNED_OFF && opts.nightShifts.includes(planned);
  return !!opts.ownNight;
}
function plannedOvernight(opts, date) {
  const planned = (opts.plan || {})[date];
  return (planned && opts.overnight && opts.overnight[planned]) || null;
}
function nightAllowed(opts, date) {
  if (!opts.nightShifts) return true;
  const planned = (opts.plan || {})[date];
  if (planned && planned !== PLANNED_OFF) return opts.nightShifts.includes(planned);
  if (planned === PLANNED_OFF) return true;
  return !opts.dayOnly;
}

export function normalizePunches(records, opts = {}) {
  const paired = pairPunches(records, (date) => nightAllowed(opts, date), (date) => plannedOvernight(opts, date), (date) => nightPlanned(opts, date));
  const history = opts.weeklyOffHistory || [];
  const plan = opts.plan || {};
  const hasPlan = Object.keys(plan).length > 0;
  if (!offSet(opts.weeklyOff).size && !history.length && !hasPlan) return paired;
  return paired.map(rec => {
    if (rec.offAfterNight || rec.night) return rec;
    const offDays = offSet(weeklyOffOn(opts.weeklyOff, history, rec.date));
    const offLabel = [...offDays].join(', ');
    const change = history.filter(h => h.from <= rec.date).sort((a, b) => (a.from < b.from ? 1 : -1))[0];
    const source = change ? 'from ' + change.from : 'set in Staff Master';
    const punched = !!(rec.in || rec.out);
    const planned = plan[rec.date];
    if (planned) {
      if (planned === PLANNED_OFF && rec.status === 'A' && !punched) {
        return { ...rec, status: 'WO', punchNote: 'Weekly off (planned in Shift Planner)' };
      }
      if (planned !== PLANNED_OFF && rec.status === 'WO') {
        return punched
          ? { ...rec, status: 'P', punchNote: 'Present — Shift Planner has a shift on this day' }
          : { ...rec, status: 'A', punchNote: 'Absent — Shift Planner has a shift on this day, not a weekly off' };
      }
      return rec;
    }
    if (!offDays.size) return rec;
    const isOffDay = offDays.has(weekdayOf(rec.date));
    if (isOffDay && rec.status === 'A' && !punched) {
      return { ...rec, status: 'WO', punchNote: 'Weekly off (' + offLabel + ', ' + source + ')' };
    }
    if (!isOffDay && rec.status === 'WO') {
      return punched
        ? { ...rec, status: 'P', punchNote: 'Present — weekly off is ' + offLabel + ', not ' + weekdayOf(rec.date) }
        : { ...rec, status: 'A', punchNote: 'Absent — the device marked a weekly off, but this staff member\'s weekly off is ' + offLabel };
    }
    return rec;
  });
}

/** { "<empNo>|<date>": code } (the Shift Planner) → { date: code } for one staff member */
export function planFor(roster, empNo) {
  const out = {};
  const prefix = empNo + '|';
  for (const k in roster || {}) if (k.startsWith(prefix)) out[k.slice(prefix.length)] = roster[k];
  return out;
}

function pairPunches(records, nightOk = () => true, overnightOn = () => null, nightOn = () => false) {
  const sorted = [...(records || [])].sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));
  const out = [];
  let openNight = null; // the output record of a night still waiting for its OUT
  let closeBy = MORNING_MAX_MIN; // latest next-morning punch that closes it

  for (let rec of sorted) {
    const inM = toMin(rec.in);
    // OUT equal to IN is one punch read twice (some exports repeat a lone punch as the OUT)
    const outM = toMin(rec.out) === inM ? null : toMin(rec.out);
    if (outM === null && rec.out !== undefined && inM !== null) { rec = { ...rec }; delete rec.out; }
    const keepsStatus = rec.status === 'CL' || rec.status === 'AL' || rec.status === 'CO' || rec.status === 'H';

    // 2. this morning's punch closes last night's shift
    if (openNight && rec.date === nextDay(openNight.date) && inM !== null && inM <= closeBy
        && (outM === null || outM >= EVENING_MIN) && !keepsStatus) {
      openNight.out = rec.in;
      openNight.outNextDay = true; // the OUT is on the next day (a 08:00 → 08:00 double shift is 24 h, not 0)
      openNight.punchNote = (openNight.doubleShift ? 'Double shift ' : 'Night shift ') + openNight.in + ' → ' + rec.in + (inM > MORNING_MAX_MIN ? ' next day' : ' next morning')
        + (openNight.breakPunch ? ' (' + openNight.breakPunch + ' was a break punch)' : '');
      delete openNight.doubleShift; delete openNight.breakPunch;
      openNight = null;
      if (outM !== null) {
        // the evening punch starts tonight's night shift
        const night = { ...rec, status: 'P', in: rec.out, out: undefined, night: true,
          punchNote: 'Night shift from ' + rec.out + ' (OUT punch is next morning)' };
        out.push(night);
        openNight = night;
        closeBy = (overnightOn(rec.date) || {}).closeMin || MORNING_MAX_MIN;
      } else {
        out.push({ ...rec, status: 'WO', in: undefined, out: undefined, offAfterNight: true,
          punchNote: 'Off after night duty (' + rec.in + ' was the OUT of the previous night)' });
      }
      continue;
    }
    if (openNight) {
      openNight.punchNote = (openNight.doubleShift ? 'Double shift from ' : 'Night shift from ') + openNight.in + ' (no OUT punch found next morning)';
      delete openNight.doubleShift; delete openNight.breakPunch;
      openNight = null;
    }

    // 2a. a double shift that starts in the day and runs through the night (Morning + Night 08:00 → 08:00,
    //     Afternoon + Night 13:00 → 08:00) is planned today: the first punch near its start is the IN; the day's
    //     later punches (going on break, coming back for the night) do not end it; the next morning's punch is the OUT.
    const dayNight = overnightOn(rec.date);
    if (dayNight && dayNight.startMin < EVENING_MIN && inM !== null && !keepsStatus
        && inM >= dayNight.startMin - 180 && inM <= dayNight.startMin + 240 && (outM === null || outM > inM)) {
      const night = { ...rec, status: 'P', out: undefined, night: true, doubleShift: true, breakPunch: outM !== null ? rec.out : undefined,
        punchNote: 'Double shift from ' + rec.in + (outM !== null ? ' (' + rec.out + ' was a break punch)' : '') + ' — OUT punch is next morning' };
      if (!night.breakPunch) delete night.breakPunch;
      out.push(night);
      openNight = night;
      closeBy = dayNight.closeMin || MORNING_MAX_MIN;
      continue;
    }

    // 2b. nights back to back with no lone evening punch to start the run (or the run began before the dates
    //     loaded): a night is planned today and the day reads "morning punch – evening punch" — the morning punch
    //     is the OUT of last night, the evening punch starts tonight.
    if (inM !== null && outM !== null && inM <= MORNING_MAX_MIN && outM >= EVENING_MIN && !keepsStatus && nightOn(rec.date)) {
      const night = { ...rec, status: 'P', in: rec.out, out: undefined, night: true,
        punchNote: 'Night shift from ' + rec.out + ' (' + rec.in + ' was the OUT of the previous night)' };
      out.push(night);
      openNight = night;
      closeBy = (overnightOn(rec.date) || {}).closeMin || MORNING_MAX_MIN;
      continue;
    }

    // 1. a lone evening punch starts a night shift — unless a day shift is planned (see shiftContext):
    //    then it is the OUT of a day whose IN punch is missing
    if (inM !== null && inM >= EVENING_MIN && outM === null && !keepsStatus && !nightOk(rec.date)) {
      const day = { ...rec, out: rec.in, punchNote: 'Only an evening punch (' + rec.in + ') — read as the OUT; the IN punch is missing. Counted present.' };
      delete day.in;
      if (day.status === 'A') day.status = 'P';
      out.push(day);
      continue;
    }
    const longNight = overnightOn(rec.date);
    if (inM !== null && outM === null && !keepsStatus
        && (inM >= EVENING_MIN || (longNight && inM >= longNight.startMin - 180))) {
      const night = { ...rec, status: 'P', night: true, punchNote: 'Night shift from ' + rec.in + ' (OUT punch is next ' + (longNight && longNight.closeMin > MORNING_MAX_MIN ? 'day' : 'morning') + ')' };
      out.push(night);
      openNight = night;
      closeBy = (longNight || {}).closeMin || MORNING_MAX_MIN;
      continue;
    }

    // 3. a single IN punch marked Absent is a present day with a missing OUT punch
    if (rec.status === 'A' && inM !== null && outM === null) {
      out.push({ ...rec, status: 'P', punchNote: 'Missing OUT punch — counted present' });
      continue;
    }

    out.push(rec);
  }
  if (openNight) {
    openNight.punchNote = (openNight.doubleShift ? 'Double shift from ' : 'Night shift from ') + openNight.in + ' (OUT punch not yet imported)';
    delete openNight.doubleShift; delete openNight.breakPunch;
  }
  return out;
}

/** { empNo: { records } } → same shape with normalized records for the given staff
 *  ([{ empNo, weeklyOff }], for the calendar / charts); `roster` = the Shift Planner. */
export function normalizeAttendance(attendance, staff, roster, shifts) {
  const res = {};
  for (const s of staff) {
    const a = attendance[s.empNo];
    if (a) res[s.empNo] = { ...a, records: normalizePunches(a.records, { weeklyOff: s.weeklyOff, weeklyOffHistory: s.weeklyOffHistory, plan: planFor(roster, s.empNo), ...(shifts ? shiftContext(s, shifts) : {}) }) };
  }
  return res;
}

/**
 * Combines two records for the same staff member and date — e.g. one per unit, for staff who
 * punch on more than one unit's biometric device. Importing a second file must not erase the
 * first: Present in either file wins (then leave, holiday, weekly off, absent), IN is the
 * earliest punch and OUT the latest across both. Re-importing the same file changes nothing.
 */
const STATUS_RANK = { P: 5, CL: 4, AL: 4, CO: 4, H: 3, WO: 2, A: 1 };  // AL: approved leave set by the reporting manager
export function mergeAttendanceRecord(existing, incoming) {
  if (!existing) existing = { date: incoming.date, status: incoming.status };
  const rank = (s) => STATUS_RANK[s] || 0;
  const status = rank(incoming.status) > rank(existing.status) ? incoming.status : existing.status;
  const times = [existing.in, existing.out, incoming.in, incoming.out].filter(t => toMin(t) !== null);
  const sorted = [...new Set(times)].sort((a, b) => toMin(a) - toMin(b));
  const merged = { ...existing, ...incoming, status };
  delete merged.in; delete merged.out;
  if (sorted.length) merged.in = sorted[0];
  if (sorted.length > 1) merged.out = sorted[sorted.length - 1];
  return merged;
}
