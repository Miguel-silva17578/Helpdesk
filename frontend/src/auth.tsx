import {
  createContext,
  use,
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { api, ApiError, setSessionEndHandler, type User } from "./api";
import { errorText } from "./hooks";

interface Auth {
  user: User | null;
  /** A sessão acabou sem a pessoa pedir para sair. */
  expired: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
}

const AuthContext = createContext<Auth | null>(null);

export function useAuth(): Auth {
  const auth = use(AuthContext);
  if (!auth) throw new Error("useAuth fora de AuthProvider");
  return auth;
}

/** Usuário logado, para telas que só abrem depois do login. */
export function useUser(): User {
  const { user } = useAuth();
  if (!user) throw new Error("useUser fora de uma tela protegida");
  return user;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [expired, setExpired] = useState(false);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      setUser(await api.me());
      setError(null);
    } catch (failure) {
      if (!(failure instanceof ApiError && failure.status === 401)) {
        setError(errorText(failure));
        return;
      }
      setUser(null);
    }
    setReady(true);
  }, []);

  useEffect(() => {
    setSessionEndHandler(() => {
      setUser(null);
      setExpired(true);
    });
    void refresh();
  }, [refresh]);

  useEffect(() => {
    // Outra aba pode ter saído ou entrado com outra conta: o cookie é o mesmo.
    const onVisible = () => {
      if (document.visibilityState !== "visible") return;
      api.me().then(setUser, (failure: unknown) => {
        if (failure instanceof ApiError && failure.status === 401) setUser(null);
      });
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => document.removeEventListener("visibilitychange", onVisible);
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    setUser(await api.login(email, password));
    setExpired(false);
  }, []);

  const logout = useCallback(async () => {
    try {
      await api.logout();
    } catch (failure) {
      // Sessão já encerrada equivale a sair. Em outra falha ela ainda vale,
      // então a pessoa precisa saber que não saiu.
      if (!(failure instanceof ApiError && failure.status === 401)) throw failure;
    }
    setUser(null);
    setExpired(false);
  }, []);

  const value = useMemo(
    () => ({ user, expired, login, logout, refresh }),
    [user, expired, login, logout, refresh],
  );

  if (error) {
    return (
      <main className="center">
        <p role="alert">{error}</p>
        <button type="button" className="button" onClick={() => void refresh()}>
          Tentar de novo
        </button>
      </main>
    );
  }
  if (!ready) return <main className="center">Carregando…</main>;
  return <AuthContext value={value}>{children}</AuthContext>;
}
