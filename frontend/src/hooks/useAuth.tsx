import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, getStoredToken, setStoredToken } from "@/services/api";
import type { AuthUser } from "@/types/api";

interface AuthContextValue {
  user: AuthUser | null;
  token: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (fullName: string, email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => getStoredToken());
  const [user, setUser] = useState<AuthUser | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(() => Boolean(getStoredToken()));

  const clearSession = useCallback(() => {
    setStoredToken(null);
    setToken(null);
    setUser(null);
  }, []);

  const refreshUser = useCallback(async () => {
    const activeToken = getStoredToken();
    if (!activeToken) {
      clearSession();
      setIsLoading(false);
      return;
    }
    try {
      const profile = await api.me();
      setToken(activeToken);
      setUser(profile);
    } catch {
      clearSession();
    } finally {
      setIsLoading(false);
    }
  }, [clearSession]);

  useEffect(() => {
    void refreshUser();
    const onUnauthorized = () => clearSession();
    window.addEventListener("cyvora:unauthorized", onUnauthorized);
    return () => window.removeEventListener("cyvora:unauthorized", onUnauthorized);
  }, [refreshUser, clearSession]);

  const login = async (email: string, password: string) => {
    const res = await api.login({ email: email.trim(), password });
    setStoredToken(res.access_token);
    setToken(res.access_token);
    setUser(res.user);
  };

  const register = async (fullName: string, email: string, password: string) => {
    const res = await api.register({
      full_name: fullName.trim(),
      email: email.trim(),
      password,
    });
    setStoredToken(res.access_token);
    setToken(res.access_token);
    setUser(res.user);
  };

  const logout = async () => {
    try {
      if (getStoredToken()) {
        await api.logout();
      }
    } catch {
      // Clear local session even if server revoke call fails
    } finally {
      clearSession();
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isAuthenticated: Boolean(user && token),
        isLoading,
        login,
        register,
        logout,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
