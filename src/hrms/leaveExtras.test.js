import test from 'node:test';
import assert from 'node:assert/strict';
import { halfDayAllowed, halfDayStartMin, compOffExpiry, compOffBalance } from './leaveExtras.js';

test('half-day leave: General Shift staff only; first half counts lateness from mid-shift', () => {
  assert.equal(halfDayAllowed({ name: 'General Shift 1' }), true);
  assert.equal(halfDayAllowed({ name: 'Morning Shift 1' }), false);
  assert.equal(halfDayAllowed(null), false);
  const g2 = { start: '09:00', end: '18:00' };
  assert.equal(halfDayStartMin(g2, 'first'), 13 * 60 + 30);   // 09:00–18:00 → 13:30
  assert.equal(halfDayStartMin(g2, 'second'), 9 * 60);
  assert.equal(halfDayStartMin({ start: '09:00', end: '17:00' }, 'first'), 13 * 60);
});

test('comp-off: 60 days valid; requests use the oldest credit; expired days drop out', () => {
  assert.equal(compOffExpiry('2026-11-25'), '2027-01-24');
  const credits = [
    { id: 1, earnedOn: '2026-09-01', days: 1, expiresOn: '2026-10-31' }, // expired
    { id: 2, earnedOn: '2026-11-08', days: 1, expiresOn: '2027-01-07' },
    { id: 3, earnedOn: '2026-11-20', days: 1, expiresOn: '2027-01-19' },
  ];
  let b = compOffBalance(credits, [], '2026-11-29');
  assert.equal(b.available, 2);
  b = compOffBalance(credits, [{ id: 'L1', date: '2026-12-02', status: 'Pending' }, { id: 'L2', date: '2026-11-10', status: 'Rejected' }], '2026-11-29');
  assert.equal(b.available, 1);
  assert.equal(b.credits.find(c => c.id === 2).left, 0); // oldest valid credit used first
  // a request dated before the day was earned cannot use it
  b = compOffBalance(credits, [{ id: 'L3', date: '2026-11-10', status: 'Approved' }, { id: 'L4', date: '2026-11-12', status: 'Approved' }], '2026-11-29');
  assert.deepEqual(b.unmatched, ['L4']);
  assert.equal(b.available, 1);
  // expiring within 14 days
  b = compOffBalance([{ id: 9, earnedOn: '2026-10-05', days: 1, expiresOn: '2026-12-04' }], [], '2026-11-29');
  assert.equal(b.expiringSoon.length, 1);
});
