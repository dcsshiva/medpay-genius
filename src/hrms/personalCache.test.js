import test from 'node:test';
import assert from 'node:assert/strict';
import { personalAllowed, entryKey, stampOf, canReuse, mergePersonal } from './personalCache.js';

test('only staff and reporting managers keep their own data on the device', () => {
  assert.equal(personalAllowed('staff'), true);
  assert.equal(personalAllowed('manager'), true);
  assert.equal(personalAllowed('admin'), false);
  assert.equal(entryKey('attendance', '2026-11-25_2026-12-26'), 'attendance@2026-11-25_2026-12-26');
  assert.equal(entryKey('tasks'), 'tasks');
});

test('the device copy is reused only while the server stamp is the same', () => {
  const stamps = { attendance: 't2', leaves: 't1' };
  assert.equal(canReuse({ stamp: 't2', rows: [] }, stamps, 'attendance'), true);
  assert.equal(canReuse({ stamp: 't1', rows: [] }, stamps, 'attendance'), false); // a new import since
  assert.equal(canReuse({ stamp: 'none', rows: [] }, stamps, 'tasks'), true);      // no tasks ever
  assert.equal(stampOf(stamps, 'tasks'), 'none');
  assert.equal(canReuse(undefined, stamps, 'leaves'), false);
  assert.equal(canReuse({ stamp: 't1', rows: [] }, null, 'leaves'), false);      // stamps unknown: download
});

test('merge keeps a few variants per kind (newest first) and gives up when too big', () => {
  let m = null;
  for (let i = 1; i <= 5; i++) m = mergePersonal(m, { [entryKey('attendance', 'c' + i)]: { stamp: 's', rows: [i] } }, i);
  assert.deepEqual(Object.keys(m).sort(), ['attendance@c3', 'attendance@c4', 'attendance@c5']);
  m = mergePersonal(m, { tasks: { stamp: 's', rows: [] } }, 9);
  assert.ok(m.tasks && m['attendance@c5']);
  assert.equal(mergePersonal({}, { big: { stamp: 's', rows: 'x'.repeat(2_100_000) } }), null);
});
