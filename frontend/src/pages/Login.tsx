import { useState, type FormEvent } from "react";
import { Navigate, useLocation } from "react-router";
import { MAX_PASSWORD } from "../password";
import { useAuth } from "../auth";
import { Alert, Field } from "../components";
import { useAction, useTitle } from "../hooks";

export function LoginPage() {
  useTitle("Entrar");
  const { user, expired, login } = useAuth();
  const { state } = useLocation() as { state: { from?: string } | null };
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const { run, pending, error } = useAction();

  // O destino vem do próprio app, nunca do endereço, então não há como usar
  // um link do helpdesk para levar a pessoa a outro site.
  if (user) return <Navigate to={state?.from ?? "/chamados"} replace />;

  function submit(event: FormEvent) {
    event.preventDefault();
    void run(async () => {
      try {
        await login(email.trim(), password);
      } catch (failure) {
        setPassword("");
        throw failure;
      }
    });
  }

  return (
    <main className="center">
      <form className="card narrow" onSubmit={submit}>
        <p className="brand">Helpdesk</p>
        <h1>Entrar</h1>
        {expired && !error && (
          <p className="notice" role="status">
            Sua sessão terminou. Entre de novo para continuar.
          </p>
        )}
        <Alert message={error} />
        <Field label="E-mail">
          {(props) => (
            <input
              {...props}
              type="email"
              name="email"
              autoComplete="username"
              required
              maxLength={255}
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          )}
        </Field>
        <Field label="Senha">
          {(props) => (
            <input
              {...props}
              type="password"
              name="password"
              autoComplete="current-password"
              required
              maxLength={MAX_PASSWORD}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          )}
        </Field>
        <button type="submit" className="button primary" disabled={pending}>
          {pending ? "Entrando…" : "Entrar"}
        </button>
        <p className="hint">
          Sem conta ou esqueceu a senha? Fale com o administrador do helpdesk.
        </p>
      </form>
    </main>
  );
}
