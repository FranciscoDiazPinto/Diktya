// Owns one recurring read per feature and discards unfinished reads on suspension.
export function createVisiblePolling({ document, window, interval, read, onPause = () => {} }) {
  let timer = null, active = false, pending = null;
  const visible = () => document.visibilityState !== 'hidden';

  function pause() {
    if (timer !== null) window.clearInterval(timer);
    timer = null;
    pending?.controller.abort();
    pending = null;
    onPause();
  }

  function refresh(replace = false) {
    if (!active || !visible()) return Promise.resolve();
    if (pending && !replace) return pending.result;
    pending?.controller.abort();
    const controller = new AbortController();
    const request = { controller };
    pending = request;
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]);
    request.result = read({
      signal, current: () => pending === request && !controller.signal.aborted,
    }).finally(() => {
      if (pending === request) pending = null;
    });
    return request.result;
  }

  function resume() {
    if (!active || !visible()) return Promise.resolve();
    if (timer === null) timer = window.setInterval(() => { void refresh(); }, interval);
    return refresh();
  }

  document.addEventListener?.('visibilitychange', () => {
    if (visible()) void resume();
    else pause();
  });
  window.addEventListener?.('pagehide', pause);
  window.addEventListener?.('pageshow', () => { void resume(); });

  return {
    start() { active = true; return resume(); },
    stop() { active = false; pause(); },
    refresh,
  };
}
