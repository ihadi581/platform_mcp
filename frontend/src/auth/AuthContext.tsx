import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { authApi, ensurePreCsrf, type Profile } from "../api/client";

interface AuthState {
  user: Profile | null;
  loading: boolean;
  setupRequired: boolean;
  expired: boolean;
  login: (usernameOrEmail: string, password: string, remember: boolean) => Promise<Profile>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
  completeSetup: () => Promise<void>;
  clearExpired: () => void;
  hasPermission: (permission: string) => boolean;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Profile | null>(null);
  const [loading, setLoading] = useState(true);
  const [setupRequired, setSetupRequired] = useState(false);
  const [expired, setExpired] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const profile = await authApi.me();
      setUser(profile);
      setSetupRequired(false);
      setExpired(false);
    } catch {
      setUser(null);
    }
  }, []);

  useEffect(() => {
    let active = true;
    (async () => {
      await ensurePreCsrf();
      try {
        const status = await authApi.setupStatus();
        if (!active) return;
        if (status.required) {
          setSetupRequired(true);
          setLoading(false);
          return;
        }
        try {
          const profile = await authApi.me();
          if (active) setUser(profile);
        } catch {
          if (active) setUser(null);
        }
      } catch {
        if (active) setUser(null);
      } finally {
        if (active) setLoading(false);
      }
    })();

    const onUnauthorized = () => {
      setUser((current) => {
        if (current) setExpired(true);
        return null;
      });
    };
    window.addEventListener("auth:unauthorized", onUnauthorized);
    return () => {
      active = false;
      window.removeEventListener("auth:unauthorized", onUnauthorized);
    };
  }, []);

  const login = useCallback(async (usernameOrEmail: string, password: string, remember: boolean) => {
    const csrf = await authApi.csrf();
    if (!csrf) throw new Error("Unable to initialize a secure login session");
    const profile = await authApi.login(
      { username_or_email: usernameOrEmail, password, remember_me: remember },
      csrf,
    );
    setUser(profile);
    setSetupRequired(false);
    setExpired(false);
    return profile;
  }, []);

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } finally {
      setUser(null);
    }
  }, []);

  const completeSetup = useCallback(async () => {
    setSetupRequired(false);
    await refresh();
  }, [refresh]);

  const hasPermission = useCallback(
    (permission: string) => Boolean(user?.permissions?.includes(permission)),
    [user],
  );

  const value = useMemo(
    () => ({
      user,
      loading,
      setupRequired,
      expired,
      login,
      logout,
      refresh,
      completeSetup,
      clearExpired: () => setExpired(false),
      hasPermission,
    }),
    [user, loading, setupRequired, expired, login, logout, refresh, completeSetup, hasPermission],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used within AuthProvider");
  return context;
}

export function safeNext(value: string | null): string {
  if (!value) return "/";
  if (!value.startsWith("/") || value.startsWith("//")) return "/";
  return value;
}
