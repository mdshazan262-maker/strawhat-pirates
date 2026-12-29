import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { authApi, refreshSession, setAccessToken, setSessionLostHandler, hasSessionStarted } from "./api";
import type { AdminUser } from "./types";

const FIRST_VISIT_KEY = "sp_first_visit_login";

function readFirstVisitDone(): boolean {
  try {
    return window.localStorage.getItem(FIRST_VISIT_KEY) === "1";
  } catch {
    return false;
  }
}

function persistFirstVisitDone() {
  try {
    window.localStorage.setItem(FIRST_VISIT_KEY, "1");
  } catch {
    // Storage may be blocked in private browsing; keep the in-memory state.
  }
}

interface AuthContextValue {
  user: AdminUser | null;
  booting: boolean;
  firstVisitDone: boolean;
  markFirstVisitDone: () => void;
  login: (email: string, password: string) => Promise<AdminUser>;
  applySession: (token: string, user: AdminUser) => void;
  logout: () => Promise<void>;
  setUser: (user: AdminUser | null) => void;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AdminUser | null>(null);
  const [booting, setBooting] = useState(true);
  const [firstVisitDone, setFirstVisitDone] = useState<boolean>(() => readFirstVisitDone());

  const markFirstVisitDone = useCallback(() => {
    persistFirstVisitDone();
    setFirstVisitDone(true);
  }, []);

  useEffect(() => {
    let active = true;
    setSessionLostHandler(() => {
      setAccessToken(null);
      setUser(null);
    });
    (async () => {
      try {
        const shouldRefresh =
          hasSessionStarted() ||
          (typeof document !== "undefined" && document.cookie.includes("sp_session=1"));
        const ok = shouldRefresh ? await refreshSession() : false;
        if (ok) {
          const me = await authApi.me<{ user: AdminUser }>();
          if (active) {
            setUser(me.user);
            markFirstVisitDone();
          }
        }
      } catch {
        setAccessToken(null);
        if (active) setUser(null);
      } finally {
        if (active) setBooting(false);
      }
    })();
    return () => {
      active = false;
      setSessionLostHandler(null);
    };
  }, [markFirstVisitDone]);

  const login = useCallback(
    async (email: string, password: string) => {
      const data = await authApi.login<{ access_token: string; user: AdminUser }>(email, password);
      setAccessToken(data.access_token);
      setUser(data.user);
      markFirstVisitDone();
      return data.user;
    },
    [markFirstVisitDone],
  );

  const applySession = useCallback(
    (token: string, nextUser: AdminUser) => {
      setAccessToken(token);
      setUser(nextUser);
      markFirstVisitDone();
    },
    [markFirstVisitDone],
  );

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } catch {
      // Signing out locally must still work if the server session already expired.
    }
    setAccessToken(null);
    setUser(null);
  }, []);

  const refreshUser = useCallback(async () => {
    try {
      const me = await authApi.me<{ user: AdminUser }>();
      setUser(me.user);
    } catch {
      // Session handler clears the user if the session is no longer valid.
    }
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({ user, booting, firstVisitDone, markFirstVisitDone, login, applySession, logout, setUser, refreshUser }),
    [user, booting, firstVisitDone, markFirstVisitDone, login, applySession, logout, refreshUser],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
