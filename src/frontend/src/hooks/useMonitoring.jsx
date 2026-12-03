import { useCallback, useEffect, useRef, useState } from "react";
const RESOURCES = {
  system: "/system",
  interfaces: "/interfaces",
  clients: "/clients",
  stats: "/firewall/stats",
  events: "/firewall/events?limit=200",
};
const VIEW_RESOURCES = {
  overview: ["system", "interfaces", "clients", "stats", "traffic"],
  interfaces: ["interfaces"],
  clients: ["clients"],
  firewall: ["stats", "events"],
};

export function useMonitoring(runtime, enabled, view) {
  const requested = view ? VIEW_RESOURCES[view] : null;
  const [data, setData] = useState({}),
    [error, setError] = useState(""),
    [lastSync, setLastSync] = useState(null);
  const [windowSeconds, setWindow] = useState(300),
    [busy, setBusy] = useState(false);
  const cycle = useRef(null);
  const refresh = useCallback(() => cycle.current?.(), []);
  useEffect(() => {
    let active = true,
      timer,
      controller,
      running = false,
      version = 0;
    const epoch = runtime.state.session;
    const visible = () => document.visibilityState !== "hidden";
    const stop = () => {
      version++;
      clearTimeout(timer);
      controller?.abort();
      running = false;
    };
    async function run() {
      if (
        !enabled ||
        (view && !requested) ||
        !active ||
        !visible() ||
        running ||
        runtime.state.session !== epoch
      )
        return;
      clearTimeout(timer);
      running = true;
      const currentVersion = ++version;
      controller = new AbortController();
      const signal = AbortSignal.any([
        controller.signal,
        AbortSignal.timeout(15000),
      ]);
      const current = () =>
        active && version === currentVersion && runtime.state.session === epoch;
      setBusy(true);
      const resources = {
        ...RESOURCES,
        traffic: `/interfaces/traffic?window=${windowSeconds}`,
      };
      const keys = view ? requested : Object.keys(resources);
      const failures = [];
      try {
        await Promise.all(keys.map(async (key) => {
          let response;
          try {
            response = await runtime.api.monitoringRequest(resources[key], { signal });
          } catch {
            if (!current()) return;
            failures.push(key);
            response = { status: "unavailable", data: null };
          }
          if (!current()) return;
          setData((previous) => ({ ...previous, [key]: response }));
        }));
        if (!current()) return;
        setLastSync(new Date());
        setError(failures.length
          ? "No se pudieron consultar: " + failures.join(", ") + "."
          : "");
      } finally {
        if (current()) {
          running = false;
          setBusy(false);
          if (visible()) timer = setTimeout(run, 5000);
        }
      }
    }
    const onVisibility = () => {
      stop();
      setBusy(false);
      if (visible()) void run();
    };
    cycle.current = run;
    setBusy(false);
    void run();
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      active = false;
      stop();
      document.removeEventListener("visibilitychange", onVisibility);
      if (cycle.current === run) cycle.current = null;
    };
  }, [runtime, enabled, view, requested, windowSeconds]);
  const activeData = requested
    ? Object.fromEntries(requested.filter((key) => key in data).map((key) => [key, data[key]]))
    : data;
  return { data, activeData, error, lastSync, busy, refresh, windowSeconds, setWindow };
}
