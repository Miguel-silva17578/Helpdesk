import { useState, type FormEvent } from "react";
import { api } from "../api";
import { useAuth, useUser } from "../auth";
import { Alert, Field } from "../components";
import { useAction, useTitle } from "../hooks";
import { MAX_PASSWORD, MIN_PASSWORD } from "../password";

const EMPTY = { current: "", next: "", repeat: "" };

/** Troca voluntária da senha e também a obrigatória, no primeiro acesso. */
export function ChangePasswordPage() {
  const user = useUser();
  const { refresh, logout } = useAuth();
  const forced = user.must_change_password;
  useTitle(forced ? "Crie sua senha" : "Trocar a senha");
  const [values, setValues] = useState(EMPTY);
  const [done, setDone] = useState(false);
  const { run, pending, error, setError } = useAction();

  function submit(event: FormEvent) {
    event.preventDefault();
    setDone(false);
    if (values.next !== values.repeat) {
      setError("A nova senha e a repetição não são iguais.");
      return;
    }
    void run(async () => {
      await api.changePassword(values.current, values.next);
      setValues(EMPTY);
      setDone(true);
      if (forced) await refresh();
    });
  }

  const input = (key: keyof typeof EMPTY) => ({
    value: values[key],
    onChange: (value: string) => setValues({ ...values, [key]: value }),
  });

  const form = (
    <form className="card narrow" onSubmit={submit}>
      <h1>{forced ? "Crie sua senha" : "Trocar a senha"}</h1>
      <p>
        {forced
          ? "Você entrou com uma senha provisória. Escolha uma senha só sua para continuar."
          : "Ao trocar a senha, você sai dos outros aparelhos em que entrou."}
      </p>
      <Alert message={error} />
      {done && (
        <p className="notice" role="status">
          Senha trocada.
        </p>
      )}
      {/* Ajuda o gerenciador de senhas a atualizar a conta certa. */}
      <input type="email" autoComplete="username" value={user.email} readOnly hidden />
      <Field label={forced ? "Senha provisória" : "Senha atual"}>
        {(props) => <PasswordInput {...props} {...input("current")} />}
      </Field>
      <Field
        label="Nova senha"
        hint={`Pelo menos ${MIN_PASSWORD} caracteres. Uma frase com várias palavras funciona bem.`}
      >
        {(props) => <PasswordInput {...props} {...input("next")} isNew />}
      </Field>
      <Field label="Repita a nova senha">
        {(props) => <PasswordInput {...props} {...input("repeat")} isNew />}
      </Field>
      <button type="submit" className="button primary" disabled={pending}>
        {pending ? "Salvando…" : "Salvar nova senha"}
      </button>
      {forced && (
        <button type="button" className="button link" onClick={() => void run(logout)}>
          Sair
        </button>
      )}
    </form>
  );
  return forced ? <main className="center">{form}</main> : form;
}

function PasswordInput({
  isNew = false,
  onChange,
  ...props
}: {
  id: string;
  "aria-describedby"?: string;
  value: string;
  onChange: (value: string) => void;
  isNew?: boolean;
}) {
  return (
    <input
      {...props}
      type="password"
      autoComplete={isNew ? "new-password" : "current-password"}
      required
      minLength={isNew ? MIN_PASSWORD : undefined}
      maxLength={MAX_PASSWORD}
      onChange={(event) => onChange(event.target.value)}
    />
  );
}
