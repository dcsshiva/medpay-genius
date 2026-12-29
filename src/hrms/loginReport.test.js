import test from 'node:test';
import assert from 'node:assert/strict';
import { deviceOf, istDay, activeMinutes, fmtMinutes, summarize, totals, loginFileName } from './loginReport.js';

test('device names from browser text', () => {
  assert.equal(deviceOf('Mozilla/5.0 (Linux; Android 13; SM-A135F) AppleWebKit/537.36 Chrome/120.0 Mobile Safari/537.36'), 'Android · Chrome');
  assert.equal(deviceOf('Mozilla/5.0 (iPhone; CPU iPhone OS 17_1 like Mac OS X) AppleWebKit/605.1.15 Version/17.1 Mobile/15E148 Safari/604.1'), 'iPhone · Safari');
  assert.equal(deviceOf('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36 Edg/120.0'), 'Windows · Edge');
  assert.equal(deviceOf(''), 'Unknown');
});

test('India day, active minutes (capped) and their text', () => {
  assert.equal(istDay('2026-12-29T20:00:00Z'), '2026-12-30'); // 1:30 AM IST
  assert.equal(activeMinutes({ in: '2026-12-01T03:00:00Z', lastActive: '2026-12-01T05:05:00Z' }), 125);
  assert.equal(activeMinutes({ in: '2026-12-01T03:00:00Z', lastActive: '2026-12-04T03:00:00Z' }), 720);
  assert.equal(activeMinutes({ in: '2026-12-01T03:00:00Z' }), 0);
  assert.equal(fmtMinutes(125), '2 h 05 m');
  assert.equal(fmtMinutes(0), '—');
});

test('per-person summary with role filter and statuses', () => {
  const data = {
    people: [
      { userId: 'm', name: 'MEENA', role: 'Reporting manager', active: true, lastSignIn: '2026-12-20T03:00:00Z' },
      { userId: 's', name: 'PRIYA', role: 'Staff', active: true, lastSignIn: '2026-12-02T03:00:00Z' },
      { userId: 'n', name: 'NEW', role: 'Staff', active: true, lastSignIn: null },
      { userId: 'old', name: 'LEFT', role: 'Staff', active: false, lastSignIn: null },
      { userId: 'a', name: 'HR', role: 'Administrator', active: true },
    ],
    logins: [
      { userId: 'm', in: '2026-12-20T03:00:00Z', lastActive: '2026-12-20T04:00:00Z', agent: 'Android Chrome/1' },
      { userId: 'm', in: '2026-12-22T03:00:00Z', lastActive: '2026-12-22T03:30:00Z', agent: 'Android Chrome/1' },
    ],
    screens: [{ userId: 'm', day: '2026-12-21', screen: 'Admin · Leave & Permission', uses: 3, first: '2026-12-21T03:00:00Z', last: '2026-12-21T05:00:00Z' }],
  };
  const all = summarize(data);
  assert.deepEqual(all.map(r => r.person.name), ['MEENA', 'NEW', 'PRIYA', 'HR']); // managers, staff, admins; inactive hidden
  const m = all[0];
  assert.equal(m.signIns, 2); assert.equal(m.daysActive, 3); assert.equal(m.activeMin, 90);
  assert.deepEqual(m.devices, ['Android · Chrome']);
  assert.equal(m.lastIn, '2026-12-22T03:00:00Z');
  assert.equal(m.screens[0].uses, 3);
  assert.equal(all.find(r => r.person.name === 'PRIYA').status, 'Not in this period');
  assert.equal(all.find(r => r.person.name === 'NEW').status, 'Never signed in');
  assert.deepEqual(summarize(data, { role: 'staff' }).map(r => r.person.name), ['NEW', 'PRIYA']);
  assert.deepEqual(totals(all), { people: 4, used: 1, notInPeriod: 1, never: 2, signIns: 2 });
  assert.equal(loginFileName('HR Admin', new Date(2026, 11, 29, 9, 5)), 'HR Admin Login usage 29-12-2026 09-05.xlsx');
});
