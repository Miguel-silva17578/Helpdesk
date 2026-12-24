import { useCallback, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router";
import { api, ApiError, type User } from "../api";
import { useAuth, useUser } from "../auth";
import { Alert, LoadState, ProvisionalPassword } from "../components";
import { useAction, useLoad, useTitle } from "../hooks";
import { generatePassword } from "../password";
import { UserFields } from "../UserFields";
import { NotFoundPage } from "./NotFound";

export function UserDetailPage() {
  const id = Number(useParams().id);
  return Number.isSafeInteger(id) && id > 0 ? (
    <UserDetail key={id} id={id} />
  ) : (
    <NotFoundPage />
  );
}

function UserDetail({ id }: { id: number }) {
  useTitle("Editar usuário");
  const load = useCallback(() => api.getUser(id), [id]);
  const { data, error, reload } = useLoad(load);

  if (error instanceof ApiError && [404, 422].includes(error.status)) {
    return <NotFoundPage />;
  }
  if (!data) return <LoadState error={error} onRetry={reload} />;
  return (
    <>
      <p className="back">
        <Link to="/usuarios">Voltar aos usuários</Link>
      </p>
      <EditForm user={data} />
      <ResetPassword user={data} />
    </>
  );
}

function EditForm({ user }: { user: User }) {
  const { refresh } = useAuth();
  const isSelf = useUser().id === user.id;
  const [saved, setSaved] = useState(user);
  const [values, setValues] = useState(user);
  const [done, setDone] = useState(false);
  const { run, pending, error } = useAction();

  function change(changes: Partial<User>) {
    setDone(false);
    setValues({ ...values, ...changes });
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    void run(async () => {
      // Envia só o que mudou, para não desfazer uma alteração feita por outro
      // administrador enquanto esta tela estava aberta.
      const updated = await api.updateUser(user.id, {
        ...(values.name !== saved.name && { name: values.name }),
        ...(values.email !== saved.email && { email: values.email.trim() }),
        ...(values.role !== saved.role && { role: values.role }),
        ...(values.is_active !== saved.is_active && { is_active: values.is_active }),
      });
      setSaved(updated);
      setValues(updated);
      setDone(true);
      if (isSelf) await refresh();
    });
  }

  return (
    <form className="card form" onSubmit={submit}>
      <h1>{saved.name}</h1>
      <Alert message={error} />
      {done && (
        <p className="notice" role="status">
          Alterações salvas.
        </p>
      )}
      <UserFields values={values} onChange={change} lockRole={isSelf} />
      <label className="check">
        <input
          type="checkbox"
          checked={values.is_active}
          disabled={isSelf}
          onChange={(event) => change({ is_active: event.target.checked })}
        />
        Conta ativa
      </label>
      {saved.is_active && !values.is_active && (
        <p className="hint">
          A pessoa perde o acesso na hora. Os chamados dela ficam guardados, e os
          que ela atende podem ser assumidos por outro técnico.
        </p>
      )}
      <button type="submit" className="button primary" disabled={pending}>
        {pending ? "Salvando…" : "Salvar alterações"}
      </button>
    </form>
  );
}

function ResetPassword({ user }: { user: User }) {
  const isSelf = useUser().id === user.id;
  const [confirming, setConfirming] = useState(false);
  const [password, setPassword] = useState<string | null>(null);
  const { run, pending, error } = useAction();

  if (isSelf) {
    return (
      <p className="form">
        <Link to="/senha">Trocar a minha senha</Link>
      </p>
    );
  }

  function reset() {
    void run(async () => {
      const generated = generatePassword();
      await api.resetPassword(user.id, generated);
      setPassword(generated);
      setConfirming(false);
    });
  }

  return (
    <section className="card form">
      <h2>Senha</h2>
      <Alert message={error} />
      {password && <ProvisionalPassword name={user.name} password={password} />}
      {confirming ? (
        <>
          <p>
            A senha atual de {user.name} deixa de funcionar e a pessoa sai de todos
            os aparelhos.
          </p>
          <div className="actions">
            <button
              type="button"
              className="button danger"
              disabled={pending}
              onClick={reset}
            >
              Substituir a senha
            </button>
            <button
              type="button"
              className="button link"
              onClick={() => setConfirming(false)}
            >
              Cancelar
            </button>
          </div>
        </>
      ) : (
        <button type="button" className="button" onClick={() => setConfirming(true)}>
          Gerar senha provisória
        </button>
      )}
    </section>
  );
}
