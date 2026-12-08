import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import type { ReactNode } from 'react';
import {
  ApiError,
  getToken,
  loginRequest,
  meRequest,
  registerRequest,
  setToken,
  type ApiUser,
  type RegisterInput,
} from './api';

const USER_CACHE_KEY = 'mysenpai:user';

function readCachedUser(): ApiUser | null {
  try {
    const raw = localStorage.getItem(USER_CACHE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as ApiUser;
    return parsed && typeof parsed.id === 'string' && typeof parsed.role === 'string' ? parsed : null;
  } catch {
    return null;
  }
}

function cacheUser(user: ApiUser | null): void {
  try {
    if (user) localStorage.setItem(USER_CACHE_KEY, JSON.stringify(user));
    else localStorage.removeItem(USER_CACHE_KEY);
  } catch {
    // A blocked cache only costs an extra sign-in when offline.
  }
}

interface AuthContextValue {
  user: ApiUser | null;
  loading: boolean;
  error: string;
  signIn: (email: string, password: string) => Promise<void>;
  signUp: (input: RegisterInput) => Promise<ApiUser>;
  signOut: () => void;
  refresh: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<ApiUser | null>(() => readCachedUser());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const refresh = useCallback(async () => {
    if (!getToken()) {
      cacheUser(null);
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const nextUser = await meRequest();
      cacheUser(nextUser);
      setUser(nextUser);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        setToken(null);
        cacheUser(null);
        setUser(null);
      } else if (readCachedUser()) {
        // Offline or a server blip: keep the last known session instead of
        // throwing the child back to the sign-in screen.
        setUser(readCachedUser());
      } else {
        setUser(null);
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  useEffect(() => {
    const onUnauthorized = () => {
      cacheUser(null);
      setUser(null);
    };
    window.addEventListener('mysenpai:unauthorized', onUnauthorized);
    return () => window.removeEventListener('mysenpai:unauthorized', onUnauthorized);
  }, []);

  const signIn = useCallback(async (email: string, password: string) => {
    setError('');
    try {
      const result = await loginRequest(email, password);
      setToken(result.access_token);
      cacheUser(result.user);
      setUser(result.user);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Could not sign in.';
      setError(message);
      throw err;
    }
  }, []);

  const signUp = useCallback(async (input: RegisterInput) => {
    setError('');
    try {
      const result = await registerRequest(input);
      setToken(result.access_token);
      cacheUser(result.user);
      setUser(result.user);
      return result.user;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Could not create your account.';
      setError(message);
      throw err;
    }
  }, []);

  const signOut = useCallback(() => {
    setToken(null);
    cacheUser(null);
    setUser(null);
  }, []);

  const value = useMemo(
    () => ({ user, loading, error, signIn, signUp, signOut, refresh }),
    [user, loading, error, signIn, signUp, signOut, refresh],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error('useAuth must be used inside AuthProvider');
  return value;
}
