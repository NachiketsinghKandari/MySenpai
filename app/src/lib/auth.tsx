import { messageOf } from './errors';
import { clearApiCache } from './api/cache';
import { UNAUTHORIZED_EVENT, USER_KEY } from './storageKeys';
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import type { ReactNode } from 'react';
import {
  ApiError,
  getToken,
  loginRequest,
  meRequest,
  registerRequest,
  setToken,
  updateProfileRequest,
  type ApiUser,
  type AuthResult,
  type PrimaryLanguage,
  type RegisterInput,
} from './api';

function readCachedUser(): ApiUser | null {
  try {
    const raw = localStorage.getItem(USER_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as ApiUser;
    return parsed && typeof parsed.id === 'string' && typeof parsed.role === 'string' ? parsed : null;
  } catch {
    return null;
  }
}

function cacheUser(user: ApiUser | null): void {
  try {
    if (user) localStorage.setItem(USER_KEY, JSON.stringify(user));
    else localStorage.removeItem(USER_KEY);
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
  updatePrimaryLanguage: (language: PrimaryLanguage) => Promise<void>;
  signOut: () => void;
  refresh: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<ApiUser | null>(() => readCachedUser());
  // A cached identity is enough to render the shell. The network check runs in
  // the background; blocking first paint on /api/me made a slow round trip
  // look like a slow app.
  const [loading, setLoading] = useState(
    () => Boolean(getToken()) && !readCachedUser(),
  );
  const [error, setError] = useState('');

  const refresh = useCallback(async () => {
    if (!getToken()) {
      clearApiCache();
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
        clearApiCache();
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
      clearApiCache();
      cacheUser(null);
      setUser(null);
    };
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
  }, []);

  const applyAuthResult = useCallback((result: AuthResult): ApiUser => {
    clearApiCache();
    setToken(result.access_token);
    cacheUser(result.user);
    setUser(result.user);
    return result.user;
  }, []);

  const signIn = useCallback(async (email: string, password: string) => {
    setError('');
    try {
      applyAuthResult(await loginRequest(email, password));
    } catch (err) {
      const message = messageOf(err, 'Could not sign in.');
      setError(message);
      throw err;
    }
  }, [applyAuthResult]);

  const signUp = useCallback(async (input: RegisterInput) => {
    setError('');
    try {
      return applyAuthResult(await registerRequest(input));
    } catch (err) {
      const message = messageOf(err, 'Could not create your account.');
      setError(message);
      throw err;
    }
  }, [applyAuthResult]);

  const updatePrimaryLanguage = useCallback(async (language: PrimaryLanguage) => {
    const nextUser = await updateProfileRequest(language);
    clearApiCache();
    cacheUser(nextUser);
    setUser(nextUser);
  }, []);

  const signOut = useCallback(() => {
    clearApiCache();
    setToken(null);
    cacheUser(null);
    setUser(null);
  }, []);

  const value = useMemo(
    () => ({
      user,
      loading,
      error,
      signIn,
      signUp,
      updatePrimaryLanguage,
      signOut,
      refresh,
    }),
    [
      user,
      loading,
      error,
      signIn,
      signUp,
      updatePrimaryLanguage,
      signOut,
      refresh,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error('useAuth must be used inside AuthProvider');
  return value;
}
