// Session : jeton en mémoire et dans sessionStorage.
//
// Mode local (prototype mono-utilisateur, LOCAL_MODE de l'API) : au démarrage,
// l'application demande une session à POST /local/session ; l'API répond 404
// quand le mode local est désactivé, et l'application revient alors à la
// connexion par e-mail et mot de passe.
//
// Compromis : sessionStorage garde la session au rechargement de l'onglet et
// l'efface à sa fermeture, mais reste lisible par un script injecté (XSS).
// Un cookie HttpOnly serait plus sûr ; il demanderait une gestion CSRF, hors
// périmètre de ce prototype.

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import { api, ApiError, setToken, setUnauthorizedHandler } from "../api/client";
import type { LocalSession, Token, User } from "../api/types";

const STORAGE_KEY = "stochastiq.token";

interface AuthState {
  user: User | null;
  loading: boolean;
  /** Projet unique du mode local, ou null en mode équipe. */
  localProjectId: number | null;
  /** Erreur bloquante au démarrage (API injoignable en mode local). */
  startupError: string | null;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, name: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthState | null>(null);

function readStoredToken(): string | null {
  try {
    return sessionStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

function storeToken(value: string | null): void {
  setToken(value);
  try {
    if (value) sessionStorage.setItem(STORAGE_KEY, value);
    else sessionStorage.removeItem(STORAGE_KEY);
  } catch {
    // Stockage indisponible : la session reste en mémoire seulement.
  }
}

function isLocalSession(value: unknown): value is LocalSession {
  const session = value as LocalSession | null;
  return !!session && typeof session.access_token === "string" && typeof session.project_id === "number" && !!session.user;
}

/** ``tryLocal`` : demander d'abord une session locale (vrai dans l'application, faux par défaut dans les tests). */
export function AuthProvider({ children, tryLocal = false }: { children: ReactNode; tryLocal?: boolean }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [localProjectId, setLocalProjectId] = useState<number | null>(null);
  const [startupError, setStartupError] = useState<string | null>(null);
  const navigate = useNavigate();
  const location = useLocation();

  const logout = useCallback(() => {
    storeToken(null);
    setUser(null);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      if (localProjectId !== null) {
        // Mode local : jeton expiré, on redemande simplement une session.
        window.location.reload();
        return;
      }
      logout();
      const next = encodeURIComponent(location.pathname + location.search);
      navigate(`/login?next=${next}`, { replace: true });
    });
  }, [logout, navigate, location.pathname, location.search, localProjectId]);

  useEffect(() => {
    let cancelled = false;
    async function start() {
      if (tryLocal) {
        try {
          const session = await api.post<unknown>("/local/session");
          if (cancelled) return;
          if (isLocalSession(session)) {
            storeToken(session.access_token);
            setUser(session.user);
            setLocalProjectId(session.project_id);
            setLoading(false);
            return;
          }
        } catch (err) {
          if (cancelled) return;
          if (err instanceof ApiError && err.status === 0) {
            setStartupError(err.message);
            setLoading(false);
            return;
          }
          // 404 : mode local désactivé, connexion classique.
        }
      }
      const stored = readStoredToken();
      if (!stored) {
        setLoading(false);
        return;
      }
      setToken(stored);
      try {
        const me = await api.get<User>("/me");
        if (!cancelled) setUser(me);
      } catch {
        storeToken(null);
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void start();
    return () => {
      cancelled = true;
    };
  }, [tryLocal]);

  const login = useCallback(async (email: string, password: string) => {
    const token = await api.post<Token>("/auth/login", { email, password });
    storeToken(token.access_token);
    setUser(await api.get<User>("/me"));
  }, []);

  const register = useCallback(
    async (email: string, name: string, password: string) => {
      await api.post<User>("/auth/register", { email, name, password });
      await login(email, password);
    },
    [login],
  );

  const value = useMemo(
    () => ({ user, loading, localProjectId, startupError, login, register, logout }),
    [user, loading, localProjectId, startupError, login, register, logout],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth doit être utilisé dans AuthProvider");
  return context;
}
