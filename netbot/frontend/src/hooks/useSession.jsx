import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createApi } from "../../modules/api.mjs";

const teamMode = "netbot_team_mode";
function rememberTeamMode(active) {
  try {
    if (active) sessionStorage.setItem(teamMode, "1");
    else sessionStorage.removeItem(teamMode);
  } catch {
    // Preferencia de pantalla opcional.
  }
}
function initialScreen() {
  try {
    return sessionStorage.getItem(teamMode) === "1" ? "login" : "guest";
  } catch {
    return "guest";
  }
}

const browserHeaders = { "X-Netbot-Browser": "1" };
const defaultFetch = (...args) => fetch(...args);
export function useSession({
  fetcher = defaultFetch,
  storage = localStorage,
} = {}) {
  const state = useRef({ user: null, session: 0 }).current;
  const [user, setUser] = useState(null),
    [screen, setScreen] = useState(initialScreen);
  const [message, setMessage] = useState("");
  const [restoring, setRestoring] = useState(true);
  const attempt = useRef(0),
    expireRef = useRef(() => {}),
    mounted = useRef(true);
  const api = useMemo(
    () =>
      createApi({
        fetch: fetcher,
        localStorage: storage,
        state,
        baseUrl: "",
        onSessionExpired: () => expireRef.current(),
      }),
    [state, fetcher, storage],
  );
  const signOut = useCallback(
    (notice = "", expired = false) => {
      const tokens = api.getStoredTokens();
      attempt.current++;
      state.session++;
      state.user = null;
      api.clearTokens();
      setUser(null);
      setMessage(notice);
      rememberTeamMode(expired);
      setScreen(expired ? "login" : "guest");
      if (tokens?.refresh_token)
        api
          .apiRequest("/auth/logout", {
            method: "POST",
            body: JSON.stringify({ refresh_token: tokens.refresh_token }),
          })
          .catch(() => {});
    },
    [api, state],
  );
  expireRef.current = () =>
    signOut("Tu sesión expiró. Inicia sesión nuevamente.", true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      attempt.current++;
      state.session++;
      state.user = null;
      api.clearTokens();
    };
  }, [api, state]);
  useEffect(() => {
    let cancelled = false;
    const epoch = state.session;
    const current = () => !cancelled && state.session === epoch;
    async function restore() {
      try {
        const tokens = await api.apiRequest("/auth/session", {
          headers: browserHeaders,
          cache: "no-store",
        });
        if (!current() || !tokens?.access_token) return;
        const person = await api.apiRequest("/auth/me", {}, tokens.access_token);
        if (!current()) return;
        rememberTeamMode(true);
        api.setTokens(tokens);
        state.session++;
        state.user = person;
        setUser(person);
      } catch {
        // Una cookie vencida o una API indisponible deja disponible el login.
      } finally {
        if (!cancelled) setRestoring(false);
      }
    }
    void restore();
    return () => { cancelled = true; };
  }, [api, state]);
  useEffect(() => {
    if (!user) return;
    let timer;
    const check = () => {
      clearTimeout(timer);
      const encoded = api.getStoredTokens()?.access_token?.split(".")[1];
      try {
        const exp = JSON.parse(
          atob(encoded.replace(/-/g, "+").replace(/_/g, "/")),
        ).exp;
        if (!Number.isFinite(exp)) return;
        const remaining = exp * 1000 - Date.now();
        if (remaining <= 0) {
          expireRef.current();
          return;
        }
        timer = setTimeout(check, Math.min(remaining, 2147483647));
      } catch {
        /* El servidor sigue validando firma y sesión. */
      }
    };
    check();
    document.addEventListener("visibilitychange", check);
    window.addEventListener("pageshow", check);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", check);
      window.removeEventListener("pageshow", check);
    };
  }, [user, api]);
  const authenticate = useCallback(
    async (path, body) => {
      const currentAttempt = ++attempt.current,
        epoch = state.session;
      const current = () =>
        mounted.current &&
        currentAttempt === attempt.current &&
        epoch === state.session;
      const tokens = await api.apiRequest(path, {
        method: "POST",
        headers: browserHeaders,
        body: JSON.stringify(body),
      });
      if (!current()) return;
      const person = await api.apiRequest("/auth/me", {}, tokens.access_token);
      if (!current()) return;
      rememberTeamMode(true);
      api.setTokens(tokens);
      state.session++;
      state.user = person;
      setMessage("");
      setUser(person);
    },
    [api, state],
  );
  const login = useCallback(
    (email, password) => authenticate("/auth/login", { email, password }),
    [authenticate],
  );
  const loginGoogle = useCallback(
    (credential, challengeToken) =>
      authenticate("/auth/google", {
        credential,
        challenge_token: challengeToken,
      }),
    [authenticate],
  );
  const openScreen = useCallback((next) => {
    attempt.current++;
    setMessage("");
    rememberTeamMode(next === "login");
    setScreen(next);
  }, []);
  return {
    api,
    state,
    user,
    screen,
    message,
    restoring,
    login,
    loginGoogle,
    signOut,
    openScreen,
  };
}
