import { useCallback, useEffect, useState } from "react";
import { api } from "../services/api";
import { AuthContext } from "./useAuth";

const TOKEN_STORAGE_KEY = "tufike_access_token";

export function AuthProvider({ children }) {
  const initialToken = localStorage.getItem(TOKEN_STORAGE_KEY) || "";
  const [token, setToken] = useState(initialToken);
  const [user, setUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(Boolean(initialToken));

  const persistToken = useCallback((nextToken) => {
    setToken(nextToken || "");
    if (nextToken) {
      localStorage.setItem(TOKEN_STORAGE_KEY, nextToken);
      api.defaults.headers.common.Authorization = `Bearer ${nextToken}`;
      setAuthLoading(true);
    } else {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
      delete api.defaults.headers.common.Authorization;
      setUser(null);
      setAuthLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!token) return;

    api.defaults.headers.common.Authorization = `Bearer ${token}`;
    let active = true;

    async function loadUser() {
      try {
        const { data } = await api.get("/api/v1/auth/me");
        if (active) setUser(data.user || null);
      } catch {
        if (active) {
          localStorage.removeItem(TOKEN_STORAGE_KEY);
          delete api.defaults.headers.common.Authorization;
          setToken("");
          setUser(null);
        }
      } finally {
        if (active) setAuthLoading(false);
      }
    }

    loadUser();
    return () => {
      active = false;
    };
  }, [token]);

  async function login(email, password) {
    const { data } = await api.post("/api/v1/auth/login", { email, password });
    persistToken(data.access_token);
    setUser(data.user);
    return data.user;
  }

  async function register({ email, full_name, password, privacy_consent }) {
    const { data } = await api.post("/api/v1/auth/register", {
      email,
      full_name,
      password,
      privacy_consent,
    });
    persistToken(data.access_token);
    setUser(data.user);
    return data.user;
  }

  async function deleteAccount(password) {
    await api.delete("/api/v1/auth/account", { data: { password } });
    persistToken("");
  }

  function logout() {
    persistToken("");
  }

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        authLoading,
        isAuthenticated: Boolean(user && token),
        login,
        register,
        deleteAccount,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
