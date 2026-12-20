import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { googleLogin, login as apiLogin, logout as apiLogout, me as apiMe, register as apiRegister, type User } from "./api";
import { DEFAULT_DEMO_EMAIL, DEMO_MODE } from "../demo/config";

interface AuthState {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<User>;
  loginWithGoogle: (credential: string) => Promise<User>;
  register: (email: string, password: string, role?: string) => Promise<User>;
  logout: () => void;
  refresh: () => Promise<void>;
  /** Demo mode only: become another demo account without a password. */
  switchTo: (email: string) => Promise<User>;
}

const Ctx = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const qc = useQueryClient();

  const refresh = useCallback(async () => {
    const token = localStorage.getItem("studio.access");
    if (!token && !DEMO_MODE) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      setUser(await apiMe());
    } catch {
      // Demo mode has no sign-in wall: fall back to the default demo account.
      setUser(DEMO_MODE ? (await apiLogin(DEFAULT_DEMO_EMAIL, "demo")).user : null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const login = useCallback(async (email: string, password: string) => {
    const pair = await apiLogin(email, password);
    setUser(pair.user);
    return pair.user;
  }, []);

  const loginWithGoogle = useCallback(async (credential: string) => {
    const pair = await googleLogin(credential);
    setUser(pair.user);
    return pair.user;
  }, []);

  const register = useCallback(async (email: string, password: string, role = "creator") => {
    const pair = await apiRegister({ email, password, role });
    setUser(pair.user);
    return pair.user;
  }, []);

  const logout = useCallback(() => {
    apiLogout();
    setUser(null);
  }, []);

  const switchTo = useCallback(
    async (email: string) => {
      const pair = await apiLogin(email, "demo");
      qc.clear();
      setUser(pair.user);
      return pair.user;
    },
    [qc]
  );

  const value = useMemo(
    () => ({ user, loading, login, loginWithGoogle, register, logout, refresh, switchTo }),
    [user, loading, login, loginWithGoogle, register, logout, refresh, switchTo]
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth(): AuthState {
  const v = useContext(Ctx);
  if (!v) throw new Error("useAuth must be used inside AuthProvider");
  return v;
}
