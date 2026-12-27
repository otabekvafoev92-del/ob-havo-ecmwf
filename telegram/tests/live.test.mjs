// OSMON LIVE: one start per half hour, after the airports' :00 and :30 reports; paused by post_off_live.
import test from 'node:test';
import assert from 'node:assert/strict';
import { d1 } from './d1.mjs';
const calls = [];
globalThis.fetch = async (url, o = {}) => { calls.push(String(url)); return { ok: true, status: 204, json: async () => ({}), text: async () => '' }; };
const { liveSlot, liveWatch } = await import('../worker.js');

test('the half-hour slots', () => {
  assert.equal(liveSlot(Date.parse('2026-12-27T05:10:00Z')), 'live_d_2026-12-27T05_a');
  assert.equal(liveSlot(Date.parse('2026-12-27T05:40:00Z')), 'live_d_2026-12-27T05_b');
  assert.equal(liveSlot(Date.parse('2026-12-27T05:00:00Z')), null);
  assert.equal(liveSlot(Date.parse('2026-12-27T05:30:00Z')), null);
});

test('starts once per slot, not when paused', async () => {
  const env = { DB: d1().D1, GH_DISPATCH: 'x' }; calls.length = 0;
  assert.equal(await liveWatch(env, Date.parse('2026-12-27T05:10:00Z')), 'started');
  assert.equal(await liveWatch(env, Date.parse('2026-12-27T05:20:00Z')), 'already');
  assert.ok(calls.some(u => u.includes('/actions/workflows/osmon-live.yml/dispatches')));
  const env2 = { DB: d1("INSERT INTO meta VALUES ('post_off_live', '1');").D1, GH_DISPATCH: 'x' };
  assert.equal(await liveWatch(env2, Date.parse('2026-12-27T05:10:00Z')), 'paused');
});
