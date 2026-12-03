import test from 'node:test';
import assert from 'node:assert/strict';
import { createVisiblePolling } from '../modules/visible-polling.mjs';

test('pauses and invalidates a slow read in the background and resumes one fresh cycle', async () => {
  const document = new EventTarget();
  document.visibilityState = 'visible';
  const window = new EventTarget();
  const timers = new Map();
  let nextTimer = 0;
  window.setInterval = callback => {
    timers.set(++nextTimer, callback);
    return nextTimer;
  };
  window.clearInterval = id => timers.delete(id);
  const reads = [];
  const poll = createVisiblePolling({
    document, window, interval: 15000,
    read: context => new Promise(resolve => reads.push({ ...context, resolve })),
  });

  const initial = poll.start();
  timers.values().next().value();
  assert.equal(reads.length, 1);
  document.visibilityState = 'hidden';
  document.dispatchEvent(new Event('visibilitychange'));
  assert.equal(reads[0].signal.aborted, true);
  assert.equal(reads[0].current(), false);
  assert.equal(timers.size, 0);
  await poll.refresh();
  assert.equal(reads.length, 1);

  document.visibilityState = 'visible';
  document.dispatchEvent(new Event('visibilitychange'));
  window.dispatchEvent(new Event('pageshow'));
  assert.equal(reads.length, 2);
  assert.equal(timers.size, 1);
  reads[0].resolve();
  await initial;
  assert.equal(reads[1].current(), true);

  const resumed = poll.refresh();
  window.dispatchEvent(new Event('pagehide'));
  assert.equal(reads[1].signal.aborted, true);
  assert.equal(timers.size, 0);
  reads[1].resolve();
  await resumed;
  poll.stop();
});
