import { useState, type FormEvent } from "react";
import { Link } from "react-router";
import { api } from "../api";
import { Alert, ProvisionalPassword } from "../components";
import { useAction, useTitle } from "../hooks";
import { generatePassword } from "../password";
import { UserFields, type UserValues } from "../UserFields";

const EMPTY: UserValues = { name: "", email: "", role: "customer" };

export function NewUserPage() {
  useTitle("Criar usuário");
  const [values, setValues] = useState(EMPTY);
  const [created, setCreated] = useState<{ name: string; password: string } | null>(
    null,
  );
  const { run, pending, error } = useAction();

  function submit(event: FormEvent) {
    event.preventDefault();
    void run(async () => {
      const password = generatePassword();
      const user = await api.createUser({
        ...values,
        email: values.email.trim(),
        password,
      });
      setCreated({ name: user.name, password });
    });
  }

  if (created) {
    return (
      <div className="card form">
        <h1>Usuário criado</h1>
        <ProvisionalPassword {...created} />
        <div className="actions">
          <Link className="button primary" to="/usuarios">
            Ver usuários
          </Link>
          <button
            type="button"
            className="button link"
            onClick={() => {
              setValues(EMPTY);
              setCreated(null);
            }}
          >
            Criar outro
          </button>
        </div>
      </div>
    );
  }

  return (
    <form className="card form" onSubmit={submit}>
      <h1>Criar usuário</h1>
      <Alert message={error} />
      <UserFields
        values={values}
        onChange={(changes) => setValues({ ...values, ...changes })}
      />
      <p className="hint">Uma senha provisória será gerada ao criar o usuário.</p>
      <div className="actions">
        <button type="submit" className="button primary" disabled={pending}>
          {pending ? "Criando…" : "Criar usuário"}
        </button>
        <Link to="/usuarios">Cancelar</Link>
      </div>
    </form>
  );
}
