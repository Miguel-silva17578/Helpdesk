import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router";
import { api, type Category } from "../api";
import { Alert, Field, Options } from "../components";
import { useAction, useTitle } from "../hooks";
import { CATEGORY } from "../labels";

export function NewTicketPage() {
  useTitle("Abrir chamado");
  const navigate = useNavigate();
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState<Category | "">("");
  const [description, setDescription] = useState("");
  const { run, pending, error } = useAction();

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!category) return;
    void run(async () => {
      const ticket = await api.createTicket({ title, description, category });
      await navigate(`/chamados/${ticket.id}`, { replace: true });
    });
  }

  return (
    <form className="card form" onSubmit={submit}>
      <h1>Abrir chamado</h1>
      <Alert message={error} />
      <Field label="Título" hint="Resuma o problema em uma frase.">
        {(props) => (
          <input
            {...props}
            required
            minLength={3}
            maxLength={150}
            value={title}
            onChange={(event) => setTitle(event.target.value)}
          />
        )}
      </Field>
      <Field label="Categoria">
        {(props) => (
          <select
            {...props}
            required
            value={category}
            onChange={(event) => setCategory(event.target.value as Category)}
          >
            <option value="" disabled>
              Escolha uma opção
            </option>
            <Options labels={CATEGORY} />
          </select>
        )}
      </Field>
      <Field
        label="Descrição"
        hint="Conte o que aconteceu, desde quando e o que você já tentou. Não escreva senhas aqui."
      >
        {(props) => (
          <textarea
            {...props}
            required
            rows={8}
            maxLength={10_000}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
          />
        )}
      </Field>
      <div className="actions">
        <button type="submit" className="button primary" disabled={pending}>
          {pending ? "Abrindo…" : "Abrir chamado"}
        </button>
        <Link to="/chamados">Cancelar</Link>
      </div>
    </form>
  );
}
