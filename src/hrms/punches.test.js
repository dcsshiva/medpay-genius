import { test } from 'node:test';
import assert from 'node:assert/strict';
import { normalizePunches, normalizeAttendance } from './punches.js';

const r = (date, status, inT, outT) => ({ date, status, ...(inT ? { in: inT } : {}), ...(outT ? { out: outT } : {}) });
const brief = (list) => list.map(x => `${x.date.slice(8)} ${x.status} ${x.in || '-'}-${x.out || '-'}`);

test('night stretch: lone evening punch, then morning-OUT + evening-IN days, then a lone morning OUT (Agalya, 19–22 Oct)', () => {
  const got = normalizePunches([
    r('2026-10-18', 'P', '08:05', '15:12'),
    r('2026-10-19', 'A', '20:09'),
    r('2026-10-20', 'P', '08:27', '20:09'),
    r('2026-10-21', 'P', '08:50', '20:01'),
    r('2026-10-22', 'A', '08:34'),
  ]);
  assert.deepEqual(brief(got), [
    '18 P 08:05-15:12',          // ordinary day shift, untouched
    '19 P 20:09-08:27',          // night 1: was Absent
    '20 P 20:09-08:50',          // night 2
    '21 P 20:01-08:34',          // night 3
    '22 WO ---',                 // only the OUT of night 3: off after night duty, no deduction
  ]);
  assert.ok(got[1].night && got[2].night && got[3].night);
  assert.ok(got[4].offAfterNight);
  assert.match(got[1].punchNote, /Night shift 20:09 → 08:27/);
});

test('a night can start on a weekly-off day (Siva, 18 Oct)', () => {
  const got = normalizePunches([r('2026-10-18', 'WO', '20:02'), r('2026-10-19', 'P', '08:18', '19:55')]);
  assert.deepEqual(brief(got), ['18 P 20:02-08:18', '19 P 19:55--']);
  assert.match(got[1].punchNote, /OUT punch not yet imported/);
});

test('no morning punch next day: the night stays present with a note; a daytime single punch is present (Salath, 8–9 Oct)', () => {
  const got = normalizePunches([r('2026-10-08', 'A', '19:59'), r('2026-10-09', 'A', '13:01')]);
  assert.deepEqual(brief(got), ['08 P 19:59--', '09 P 13:01--']);
  assert.match(got[0].punchNote, /no OUT punch found/);
  assert.match(got[1].punchNote, /Missing OUT punch/);
});

test('ordinary days are untouched: day, afternoon and 12-hour day shifts without a preceding lone evening punch', () => {
  const recs = [r('2026-10-05', 'P', '13:00', '20:37'), r('2026-10-06', 'P', '08:27', '20:09'), r('2026-10-07', 'P', '07:54', '15:08'), r('2026-10-08', 'A')];
  assert.deepEqual(normalizePunches(recs), recs);
});

test('the morning after a night is an ordinary day when it has a daytime OUT punch', () => {
  const got = normalizePunches([r('2026-10-10', 'A', '20:05'), r('2026-10-11', 'P', '08:00', '15:00')]);
  assert.deepEqual(brief(got), ['10 P 20:05--', '11 P 08:00-15:00']);
});

test('leave and holidays are never re-read, and a gap of more than one day closes the night', () => {
  const got = normalizePunches([r('2026-10-10', 'A', '20:05'), r('2026-10-11', 'CL', '08:00'), r('2026-10-13', 'A', '20:00'), r('2026-10-15', 'A', '08:10')]);
  assert.deepEqual(brief(got), ['10 P 20:05--', '11 CL 08:00--', '13 P 20:00--', '15 P 08:10--']);
});

test('works across a month boundary and on unsorted input', () => {
  const got = normalizePunches([r('2026-11-01', 'P', '08:20', '20:05'), r('2026-10-31', 'A', '20:01')]);
  assert.deepEqual(brief(got), ['31 P 20:01-08:20', '01 P 20:05--']);
});

test('normalizeAttendance keeps the { empNo: { records } } shape for the listed staff only', () => {
  const att = { a: { primaryShift: 'S1', records: [r('2026-10-01', 'A', '09:05')] }, b: { records: [] } };
  const got = normalizeAttendance(att, [{ empNo: 'a' }]);
  assert.deepEqual(Object.keys(got), ['a']);
  assert.equal(got.a.primaryShift, 'S1');
  assert.equal(got.a.records[0].status, 'P');
  assert.equal(att.a.records[0].status, 'A'); // input not mutated
});

test('weekly off set in Staff Master replaces the device weekly offs (21 Oct = Wed, 18/25 Oct = Sun)', () => {
  const recs = [
    r('2026-10-18', 'WO'),             // device Sunday off, no punch  -> Absent (her off day is Wed)
    r('2026-10-21', 'A'),              // Wed, no punch                 -> weekly off
    r('2026-10-22', 'A'),              // Thu, no punch                 -> stays Absent
    r('2026-10-25', 'WO', '08:02', '15:00'), // device Sunday off, but she worked -> Present
    r('2026-10-28', 'P', '08:00', '15:00'),  // worked on her weekly off  -> stays Present
  ];
  const got = normalizePunches(recs, { weeklyOff: 'Wed' });
  assert.deepEqual(got.map(x => x.status), ['A', 'WO', 'A', 'P', 'P']);
  assert.match(got[0].punchNote, /weekly off is Wed/);
  assert.match(got[1].punchNote, /Weekly off \(Wed/);
});

test('without a weekly off set, the device weekly offs are used as they are', () => {
  const recs = [r('2026-10-18', 'WO'), r('2026-10-21', 'A')];
  assert.deepEqual(normalizePunches(recs), recs);
  assert.deepEqual(normalizePunches(recs, { weeklyOff: '' }), recs);
});

test('weekly off never touches night shifts, the day off after a night, leave or holidays', () => {
  const got = normalizePunches([
    r('2026-10-17', 'A', '20:05'),   // Sat night starts
    r('2026-10-18', 'WO', '08:10'),  // Sun: OUT of that night -> off after night (kept although Sun isn't her off day)
    r('2026-10-21', 'CL'), r('2026-10-22', 'H'),
  ], { weeklyOff: 'Wed' });
  assert.deepEqual(got.map(x => x.status), ['P', 'WO', 'CL', 'H']);
  assert.ok(got[1].offAfterNight);
});

test('normalizeAttendance passes each staff member\'s weekly off', () => {
  const att = { a: { records: [r('2026-10-21', 'A')] }, b: { records: [r('2026-10-21', 'A')] } };
  const got = normalizeAttendance(att, [{ empNo: 'a', weeklyOff: 'Wed' }, { empNo: 'b', weeklyOff: '' }]);
  assert.equal(got.a.records[0].status, 'WO');
  assert.equal(got.b.records[0].status, 'A');
});

import { mergeAttendanceRecord } from './punches.js';

test('staff on two units\' devices: the second file never erases the first', () => {
  const unit2 = { date: '2026-10-21', status: 'P', in: '09:05', out: '17:30' };
  const unit1 = { date: '2026-10-21', status: 'A' };                 // "Not Present" on the other device
  assert.deepEqual(mergeAttendanceRecord(unit2, unit1), unit2);       // Unit 1 file imported after Unit 2
  assert.deepEqual(mergeAttendanceRecord(unit1, unit2), unit2);       // …or before
});

test('punches from both units combine into the earliest IN and latest OUT', () => {
  assert.deepEqual(mergeAttendanceRecord({ date: 'd', status: 'P', in: '09:00' }, { date: 'd', status: 'A', in: '17:10' }),
    { date: 'd', status: 'P', in: '09:00', out: '17:10' });
  assert.deepEqual(mergeAttendanceRecord({ date: 'd', status: 'P', in: '08:50', out: '13:00' }, { date: 'd', status: 'P', in: '14:00', out: '18:05' }),
    { date: 'd', status: 'P', in: '08:50', out: '18:05' });
});

test('re-importing the same file changes nothing; leave and weekly off beat absent', () => {
  const rec = { date: 'd', status: 'P', in: '08:47', out: '18:01' };
  assert.deepEqual(mergeAttendanceRecord(rec, { ...rec }), rec);
  assert.equal(mergeAttendanceRecord({ date: 'd', status: 'A' }, { date: 'd', status: 'CL' }).status, 'CL');
  assert.equal(mergeAttendanceRecord({ date: 'd', status: 'WO' }, { date: 'd', status: 'A' }).status, 'WO');
  assert.deepEqual(mergeAttendanceRecord(null, { date: 'd', status: 'A' }), { date: 'd', status: 'A' });
});

test('Shift Planner WO makes that date a weekly off; a planned shift makes a weekly off a working day', () => {
  const recs = [
    r('2026-11-04', 'A'),                    // Wed, planned WO, no punch      -> weekly off
    r('2026-11-05', 'A', '09:02'),           // Thu, planned WO but punched     -> single punch = Present
    r('2026-11-08', 'WO'),                   // Sun (her weekly off), planned shift, no punch -> Absent
    r('2026-11-15', 'WO', '08:58', '17:01'), // Sun, planned shift, punched     -> Present
    r('2026-11-22', 'A'),                    // Sun, nothing planned            -> Staff Master weekly off
  ];
  const plan = { '2026-11-04': 'WO', '2026-11-05': 'WO', '2026-11-08': 'S1', '2026-11-15': 'S1' };
  const got = normalizePunches(recs, { weeklyOff: 'Sun', plan });
  assert.deepEqual(got.map(x => x.status), ['WO', 'P', 'A', 'P', 'WO']);
  assert.match(got[0].punchNote, /planned in Shift Planner/);
  assert.match(got[2].punchNote, /Shift Planner has a shift/);
  assert.match(got[4].punchNote, /set in Staff Master/);
});

test('a plan works without a Staff Master weekly off, and normalizeAttendance reads the roster', () => {
  const att = { a: { records: [r('2026-11-04', 'A'), r('2026-11-07', 'WO')] }, b: { records: [r('2026-11-04', 'A')] } };
  const roster = { 'a|2026-11-04': 'WO', 'b|2026-11-05': 'WO' };
  const got = normalizeAttendance(att, [{ empNo: 'a' }, { empNo: 'b' }], roster);
  assert.deepEqual(got.a.records.map(x => x.status), ['WO', 'WO']); // device WO on 7th untouched
  assert.equal(got.b.records[0].status, 'A');
});

import { weeklyOffOn } from './punches.js';

test('weekly off with an effective date: earlier days keep the old day, later days follow the change', () => {
  const history = [{ from: '2026-11-10', days: 'Wed' }, { from: '2026-11-20', days: '' }];
  assert.equal(weeklyOffOn('Sun', history, '2026-11-08'), 'Sun');
  assert.equal(weeklyOffOn('Sun', history, '2026-11-10'), 'Wed');
  assert.equal(weeklyOffOn('Sun', history, '2026-11-19'), 'Wed');
  assert.equal(weeklyOffOn('Sun', history, '2026-11-22'), '');   // back to the device's weekly offs
  const recs = [
    r('2026-11-08', 'A'),   // Sun, before the change → weekly off
    r('2026-11-11', 'A'),   // Wed, after the change  → weekly off
    r('2026-11-15', 'A'),   // Sun, after the change  → stays Absent
    r('2026-11-15', 'A'),
  ].slice(0, 3);
  const got = normalizePunches(recs, { weeklyOff: 'Sun', weeklyOffHistory: history });
  assert.deepEqual(got.map(x => x.status), ['WO', 'WO', 'A']);
  assert.match(got[0].punchNote, /set in Staff Master/);
  assert.match(got[1].punchNote, /Wed, from 2026-11-10/);
  // history alone, with no Staff Master day
  assert.equal(normalizePunches([r('2026-11-11', 'A')], { weeklyOffHistory: [{ from: '2026-11-01', days: 'Wed' }] })[0].status, 'WO');
});

test('an OUT equal to the IN is one punch: an evening one still starts a night shift', () => {
  const out = normalizePunches([
    { date: '2026-11-08', status: 'P', in: '19:53', out: '19:53' },
    { date: '2026-11-09', status: 'A', in: '08:02' },
    { date: '2026-11-10', status: 'P', in: '08:13', out: '08:13' },
  ]);
  assert.equal(out[0].night, true);
  assert.equal(out[0].out, '08:02');
  assert.equal(out[1].offAfterNight, true);
  assert.equal(out[2].in, '08:13');
  assert.equal(out[2].out, undefined);
});

test('a new record with the same IN and OUT keeps only the IN', () => {
  assert.deepEqual(mergeAttendanceRecord(null, { date: '2026-11-08', status: 'P', in: '08:13', out: '08:13' }),
    { date: '2026-11-08', status: 'P', in: '08:13' });
});

test('a lone evening punch on a planned day shift is the OUT of that day, not a night shift (Sugumar, 29-30 Oct)', async () => {
  const { shiftContext } = await import('./punches.js');
  const shifts = [{ code: 'S6', name: 'General Shift 2', start: '09:00' }, { code: 'S4', name: 'Night Shift 1', start: '20:00' }, { code: 'S2', name: 'Morning Shift 1', start: '08:00' }];
  const recs = [
    { date: '2026-10-29', status: 'P', in: '22:25' },
    { date: '2026-10-30', status: 'P', in: '10:19' },
    { date: '2026-11-02', status: 'A', in: '23:01' },
    { date: '2026-11-03', status: 'P', in: '09:51', out: '22:11' },
    { date: '2026-11-04', status: 'P', in: '10:19' },
  ];
  const plan = { '2026-10-29': 'S6', '2026-10-30': 'S6', '2026-11-02': 'S6', '2026-11-03': 'S6', '2026-11-04': 'S6' };
  const out = normalizePunches(recs, { plan, ...shiftContext({ shiftCode: 'S6' }, shifts) });
  assert.deepEqual(out.map(r => [r.date, r.status, r.in, r.out, !!r.night, !!r.offAfterNight]), [
    ['2026-10-29', 'P', undefined, '22:25', false, false],
    ['2026-10-30', 'P', '10:19', undefined, false, false],
    ['2026-11-02', 'P', undefined, '23:01', false, false],
    ['2026-11-03', 'P', '09:51', '22:11', false, false],
    ['2026-11-04', 'P', '10:19', undefined, false, false],
  ]);
  // a planned night shift still pairs as before
  const night = normalizePunches([{ date: '2026-10-29', status: 'A', in: '20:05' }, { date: '2026-10-30', status: 'A', in: '08:02' }],
    { plan: { '2026-10-29': 'S4' }, ...shiftContext({ shiftCode: 'S2' }, shifts) });
  assert.equal(night[0].night, true); assert.equal(night[1].offAfterNight, true);
  // nothing planned: General Shift staff never start a night; others still may
  const gen = normalizePunches([{ date: '2026-10-29', status: 'A', in: '21:00' }], shiftContext({ shiftCode: 'S6' }, shifts));
  assert.equal(gen[0].night, undefined); assert.equal(gen[0].out, '21:00');
  const rot = normalizePunches([{ date: '2026-10-29', status: 'A', in: '21:00' }], shiftContext({ shiftCode: 'S2' }, shifts));
  assert.equal(rot[0].night, true);
});

test('double shifts across midnight: AS + NS from a 13:00 punch, NS + MS closed by a 15:00 punch next day', async () => {
  const { shiftContext } = await import('./punches.js');
  const shifts = [
    { code: 'S2', name: 'Morning Shift 1', start: '08:00', end: '15:00' },
    { code: 'S4', name: 'Night Shift 1', start: '20:00', end: '08:00' },
    { code: 'X1', name: 'AS + NS', start: '13:00', end: '08:00', payDays: 2 },
    { code: 'X2', name: 'NS + MS', start: '20:00', end: '15:00', payDays: 2 },
  ];
  const ctx = shiftContext({ shiftCode: 'S2' }, shifts);
  const plan = { '2026-11-03': 'X1', '2026-11-06': 'X2' };
  const out = normalizePunches([
    r('2026-11-02', 'P', '08:01', '15:02'),
    r('2026-11-03', 'A', '13:04'),          // AS + NS starts
    r('2026-11-04', 'A', '08:03'),          // its OUT
    r('2026-11-05', 'P', '08:00', '15:00'),
    r('2026-11-06', 'A', '19:58'),          // NS + MS starts
    r('2026-11-07', 'A', '15:06'),          // its OUT, next afternoon
    r('2026-11-08', 'P', '08:02', '15:01'),
  ], { plan, ...ctx });
  assert.deepEqual(brief(out), ['02 P 08:01-15:02', '03 P 13:04-08:03', '04 WO ---', '05 P 08:00-15:00', '06 P 19:58-15:06', '07 WO ---', '08 P 08:02-15:01']);
  // without the plan a 15:06 punch the next day is not that night's OUT
  const plain = normalizePunches([r('2026-11-06', 'A', '19:58'), r('2026-11-07', 'A', '15:06')], ctx);
  assert.equal(plain[0].out, undefined);
  assert.equal(plain[1].status, 'P');
});

test('nights back to back with no lone evening punch (Vignesh Kumar, 22–26 Nov): morning + evening days are re-read when a night is planned', async () => {
  const { shiftContext } = await import('./punches.js');
  const shifts = [
    { code: 'S11', name: 'MORNING SHIFT 2', start: '08:00', end: '15:00' },
    { code: 'S12', name: 'AFTERNOON SHIFT 2', start: '14:00', end: '21:00' },
    { code: 'S13', name: 'NIGHT SHIFT 2', start: '20:00', end: '08:00' },
  ];
  const recs = [r('2026-11-22', 'P', '08:14', '19:56'), r('2026-11-23', 'P', '08:20', '20:09'), r('2026-11-24', 'P', '08:13', '20:03'),
    r('2026-11-25', 'P', '08:21', '20:12'), r('2026-11-26', 'P', '09:09'), r('2026-11-27', 'P', '13:56', '21:31')];
  const plan = { '2026-11-22': 'S13', '2026-11-23': 'S13', '2026-11-24': 'S13', '2026-11-25': 'S13', '2026-11-26': 'WO', '2026-11-27': 'S12' };
  const out = normalizePunches(recs, { plan, ...shiftContext({ shiftCode: 'S11' }, shifts) });
  assert.deepEqual(brief(out), ['22 P 19:56-08:20', '23 P 20:09-08:13', '24 P 20:03-08:21', '25 P 20:12-09:09', '26 WO ---', '27 P 13:56-21:31']);
  // the new pay cycle loaded from the day before still closes the 25th night with the 26th morning punch
  assert.deepEqual(brief(normalizePunches(recs.slice(3), { plan, ...shiftContext({ shiftCode: 'S11' }, shifts) })), ['25 P 20:12-09:09', '26 WO ---', '27 P 13:56-21:31']);
  // a long day shift (no night planned) is left alone
  const day = normalizePunches([r('2026-11-22', 'P', '08:14', '19:56')], { plan: { '2026-11-22': 'S11' }, ...shiftContext({ shiftCode: 'S11' }, shifts) });
  assert.deepEqual(brief(day), ['22 P 08:14-19:56']);
  // nothing planned: only staff whose Staff Master shift is a night shift
  assert.deepEqual(brief(normalizePunches([r('2026-11-22', 'P', '08:14', '19:56')], shiftContext({ shiftCode: 'S11' }, shifts))), ['22 P 08:14-19:56']);
  assert.deepEqual(brief(normalizePunches([r('2026-11-22', 'P', '08:14', '19:56')], shiftContext({ shiftCode: 'S13' }, shifts))), ['22 P 19:56--']);
});

test('Morning + Night double shift (08:00 → 08:00 next morning): the break punch does not end it, the next morning punch does', async () => {
  const { shiftContext } = await import('./punches.js');
  const shifts = [
    { code: 'S2', name: 'Morning Shift 1', start: '08:00', end: '15:00' },
    { code: 'S4', name: 'Night Shift 1', start: '20:00', end: '08:00' },
    { code: 'X3', name: 'Morning + Night (MS + NS)', start: '08:00', end: '08:00', payDays: 2 },
    { code: 'X1', name: 'AS + NS', start: '13:00', end: '08:00', payDays: 2 },
  ];
  const ctx = shiftContext({ shiftCode: 'S2' }, shifts);
  // the machine gives the day's first and last punch: 08:02 in, 19:58 back for the night; out 08:06 next morning
  const out = normalizePunches([
    r('2026-12-01', 'P', '08:01', '15:02'),
    r('2026-12-02', 'P', '08:02', '19:58'),
    r('2026-12-03', 'A', '08:06'),
    r('2026-12-04', 'P', '08:00', '15:00'),
  ], { plan: { '2026-12-02': 'X3' }, ...ctx });
  assert.deepEqual(brief(out), ['01 P 08:01-15:02', '02 P 08:02-08:06', '03 WO ---', '04 P 08:00-15:00']);
  assert.equal(out[1].punchNote, 'Double shift 08:02 → 08:06 next morning (19:58 was a break punch)');
  // only the morning punch on the day (no evening punch recorded) — still closed by the next morning
  assert.deepEqual(brief(normalizePunches([r('2026-12-02', 'A', '07:55'), r('2026-12-03', 'A', '08:10')], { plan: { '2026-12-02': 'X3' }, ...ctx })), ['02 P 07:55-08:10', '03 WO ---']);
  // Afternoon + Night with a break punch: 13:04 → next morning
  assert.deepEqual(brief(normalizePunches([r('2026-12-02', 'P', '13:04', '19:55'), r('2026-12-03', 'A', '08:03')], { plan: { '2026-12-02': 'X1' }, ...ctx })), ['02 P 13:04-08:03', '03 WO ---']);
  // without the plan the same day stays a long day (no guessing)
  assert.deepEqual(brief(normalizePunches([r('2026-12-02', 'P', '08:02', '19:58')], ctx)), ['02 P 08:02-19:58']);
});
