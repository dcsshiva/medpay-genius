import test from 'node:test';
import assert from 'node:assert/strict';
import { dayCode, summaryValues, summaryFormulas, buildRegister, wmhFileName, remarksFor } from './wmhRegister.js';

test('day codes follow the register', () => {
  assert.equal(dayCode({ status: 'P' }), 'P');
  assert.equal(dayCode({ status: 'WO' }), 'OFF');
  assert.equal(dayCode({ status: 'H' }), 'NH');
  assert.equal(dayCode({ status: 'H', holidayWorked: true }), 'P');
  assert.equal(dayCode({ status: 'CL', deduction: 0 }), 'CL');
  assert.equal(dayCode({ status: 'CL', deduction: 700 }), 'LOP');
  assert.equal(dayCode({ status: 'A', deduction: 0 }), 'CL');      // absence covered by CL
  assert.equal(dayCode({ status: 'A', deduction: 733 }), 'LOP');
  assert.equal(dayCode({ status: 'CO' }), 'COM');
  assert.equal(dayCode({ status: 'AL' }), 'AL');
  assert.equal(dayCode({ status: 'P', halfDay: 'first', note: 'On time · half-day leave (first half) — ½ CL' }), '/');
  assert.equal(dayCode({ status: 'P', halfDay: 'first', note: 'half-day leave (first half) — no CL left, ½ day loss of pay' }), '\\');
  assert.equal(dayCode(undefined), '');
});

test('totals match the register formulas', () => {
  const codes = ['P', 'P', 'OFF', '/', '\\', 'CL', 'LOP', 'NH', 'COM', 'AL', ''];
  assert.deepEqual(summaryValues(codes, 30), [5, 1, 1, 1.5, 1.5, 8.5, 30]);
  const f = summaryFormulas(6, 35, 4, 30);
  assert.equal(f[0], 'COUNTIF(G4:AJ4,"P")+COUNTIF(G4:AJ4,"/")/2+COUNTIF(G4:AJ4,"\\")/2+COUNTIF(G4:AJ4,"COM")+COUNTIF(G4:AJ4,"CAMP")+COUNTIF(G4:AJ4,"OOD")+COUNTIF(G4:AJ4,"AL")');
  assert.equal(f[4], 'COUNTIF(G4:AJ4,"LOP")+COUNTIF(G4:AJ4,"\\")/2');
  assert.equal(f[5], 'AK4+AL4+AM4+AN4');   // same columns as the sample (AK..AQ for a 30-day cycle)
});

test('one sheet per unit, sorted by department then name; future days and days before joining stay blank', () => {
  const cycle = { start: '2026-11-26', end: '2026-12-25', dates: Array.from({ length: 30 }, (_, i) => new Date(Date.UTC(2026, 10, 26 + i)).toISOString().slice(0, 10)) };
  const mk = (empNo, name, dept, unit, rows, doj = '') => ({ emp: { empNo, name, department: dept, designation: 'DSG1', unitCode: unit, doj }, result: { rows, summary: { lateLopDays: 0.5, lateCount: 3, extraDays: 1, clRemaining: 0, monthlyCL: 1 } } });
  const names = { dept: c => ({ D1: 'Nursing', D2: 'Admin' })[c], desg: () => 'Staff Nurse', unit: c => ({ U1: 'UNIT 1', U2: 'UNIT 2' })[c] };
  const s = buildRegister({ cycle, today: '2026-12-21', names, people: [
    mk('2', 'ZARA', 'D1', 'U1', [{ date: '2026-11-26', status: 'P' }, { date: '2026-11-27', status: 'WO' }]),
    mk('1', 'ARUN', 'D2', 'U1', [{ date: '2026-11-26', status: 'A', deduction: 0 }]),
    mk('3', 'NEW', 'D1', 'U2', [{ date: '2026-12-01', status: 'P' }], '2026-12-01'),
  ] });
  assert.deepEqual(s.map(x => [x.name, x.rows]), [['DECEMBER - UNIT 1', 2], ['DECEMBER - UNIT 2', 1]]);
  const u1 = s[0].aoa;
  assert.deepEqual([u1[3][1], u1[4][1]], ['Admin', 'Nursing']);
  assert.deepEqual(u1[1].slice(0, 8), ['S-NO', 'Department', 'EMP ID', 'Date of Joining', 'EMPLOYEE NAME', 'DESIGNATION', 26, 27]);
  assert.deepEqual(u1[2].slice(6, 8), ['THU', 'FRI']);
  assert.deepEqual(u1[4].slice(6, 8), ['P', 'OFF']);
  assert.equal(u1[4][6 + 29], '');                          // 25 Dec: after today
  assert.equal(s[1].aoa[3][6], '');                         // before joining
  assert.match(u1[4][u1[4].length - 1], /½|0.5/);
});

test('file name and remarks', () => {
  assert.equal(wmhFileName('HR Admin', new Date(2026, 11, 29, 14, 5)), 'HR Admin WMH 29-12-2026 14-05.xlsx');
  assert.equal(wmhFileName('A/B: C', new Date(2026, 0, 2, 9, 7)), 'A B C WMH 02-01-2026 09-07.xlsx');
  assert.equal(remarksFor({}), 'NIL');
  assert.match(remarksFor({ lateLopDays: 0.5, lateCount: 3 }), /0.5 day LOP for late arrivals \(3 late days\)/);
});
