import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import {
  clearStoredToken,
  getStoredToken,
  setStoredToken,
  setUnauthorizedHandler,
} from "../../api/client";
import { identityApi } from "../../api/identityApi";
import { getFriendlyApiError } from "../../utils/format";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => getStoredToken());
  const [user, setUser] = useState(null);
  const [initializing, setInitializing] = useState(() => Boolean(getStoredToken()));
  const [sessionNotice, setSessionNotice] = useState(null);
  const [authError, setAuthError] = useState(null);

  const clearSession = useCallback((notice = null) => {
    clearStoredToken();
    setToken(null);
    setUser(null);
    setSessionNotice(notice);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler((err) => {
      clearSession(
        err?.code === "TOKEN_EXPIRED"
          ? "Your session has expired. Please sign in again."
          : "Your session is no longer valid. Please sign in again."
      );
    });
    return () => setUnauthorizedHandler(null);
  }, [clearSession]);

  const refreshUser = useCallback(
    async (explicitToken) => {
      const activeToken = explicitToken ?? getStoredToken();
      if (!activeToken) {
        setUser(null);
        setInitializing(false);
        return null;
      }

      try {
        const me = await identityApi.getMe({
          token: activeToken,
          suppressUnauthorizedHandler: true,
        });
        setUser(me);
        setAuthError(null);
        return me;
      } catch (err) {
        if (err?.status === 401 || err?.code === "USER_INACTIVE") {
          clearSession(
            err.code === "TOKEN_EXPIRED"
              ? "Your session has expired. Please sign in again."
              : err.code === "USER_INACTIVE"
                ? "This account has been deactivated."
                : "Please sign in again to continue."
          );
          return null;
        }
        // Keep token intact on transient 503/network failures so user sees honest error state.
        setAuthError(getFriendlyApiError(err));
        return null;
      } finally {
        setInitializing(false);
      }
    },
    [clearSession]
  );

  useEffect(() => {
    if (token) {
      refreshUser(token);
    } else {
      setInitializing(false);
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const login = useCallback(async (credentials) => {
    setSessionNotice(null);
    setAuthError(null);
    const authData = await identityApi.login(credentials);
    setStoredToken(authData.access_token);
    setToken(authData.access_token);

    // Fetch authoritative user record from /api/v1/auth/me (including verification_status).
    try {
      const me = await identityApi.getMe({
        token: authData.access_token,
        suppressUnauthorizedHandler: true,
      });
      setUser(me);
      return me;
    } catch {
      setUser({
        ...authData.user,
        user_id: authData.user.id,
        verification_status:
          authData.user.role === "ADMIN" ? "VERIFIED" : "PENDING",
      });
      return authData.user;
    }
  }, []);

  const register = useCallback(async (payload) => {
    setSessionNotice(null);
    setAuthError(null);
    return identityApi.register(payload);
  }, []);

  const logout = useCallback(() => {
    clearSession(null);
    setAuthError(null);
  }, [clearSession]);

  const dismissNotice = useCallback(() => {
    setSessionNotice(null);
  }, []);

  const value = useMemo(
    () => ({
      token,
      user,
      isAuthenticated: Boolean(token && user),
      initializing,
      sessionNotice,
      authError,
      login,
      register,
      logout,
      refreshUser,
      dismissNotice,
    }),
    [
      token,
      user,
      initializing,
      sessionNotice,
      authError,
      login,
      register,
      logout,
      refreshUser,
      dismissNotice,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider.");
  }
  return ctx;
}
