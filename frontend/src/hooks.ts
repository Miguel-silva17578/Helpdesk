import { useCallback, useEffect, useRef, useState } from "react";

export function errorText(error: unknown): string {
  return error instanceof Error ? error.message : "Algo deu errado.";
}

/**
 * Carrega dados e recarrega quando `load` muda ou a pessoa volta para a aba.
 * `load` precisa ser estável (useCallback).
 */
export function useLoad<T>(load: () => Promise<T>) {
  // Guarda de qual `load` veio o resultado, para não mostrar dados do anterior.
  const [state, setState] = useState<{
    load: () => Promise<T>;
    data: T | null;
    error: unknown;
  }>({ load, data: null, error: null });
  // Só a resposta do pedido mais recente vale, mesmo que chegue fora de ordem.
  const latest = useRef(0);

  const reload = useCallback(async () => {
    const current = ++latest.current;
    try {
      const data = await load();
      if (current === latest.current) setState({ load, data, error: null });
    } catch (error) {
      if (current !== latest.current) return;
      setState((previous) => ({
        load,
        data: previous.load === load ? previous.data : null,
        error,
      }));
    }
  }, [load]);

  useEffect(() => {
    void reload();
    const onVisible = () => {
      if (document.visibilityState === "visible") void reload();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => document.removeEventListener("visibilitychange", onVisible);
  }, [reload]);

  const isCurrent = state.load === load;
  return {
    data: isCurrent ? state.data : null,
    error: isCurrent ? state.error : null,
    reload,
  };
}

/** Executa uma ação por vez e guarda o erro para mostrar na tela. */
export function useAction() {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const running = useRef(false);

  const run = useCallback(async (action: () => Promise<void>) => {
    if (running.current) return;
    running.current = true;
    setPending(true);
    setError(null);
    try {
      await action();
    } catch (failure) {
      setError(errorText(failure));
    } finally {
      running.current = false;
      setPending(false);
    }
  }, []);

  return { run, pending, error, setError };
}

export function useTitle(title: string) {
  useEffect(() => {
    document.title = `${title} | Helpdesk`;
  }, [title]);
}
