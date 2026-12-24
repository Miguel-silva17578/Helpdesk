import { useCallback, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router";
import {
  api,
  ApiError,
  type Category,
  type Person,
  type Priority,
  type Status,
  type Ticket,
} from "../api";
import { useUser } from "../auth";
import {
  Alert,
  Field,
  LoadState,
  Options,
  PriorityLabel,
  StatusBadge,
} from "../components";
import { errorText, useAction, useLoad, useTitle } from "../hooks";
import { CATEGORY, formatDate, PRIORITY, ROLE } from "../labels";
import { NotFoundPage } from "./NotFound";

export function TicketDetailPage() {
  const id = Number(useParams().id);
  return Number.isSafeInteger(id) && id > 0 ? (
    <TicketDetail key={id} id={id} />
  ) : (
    <NotFoundPage />
  );
}

function TicketDetail({ id }: { id: number }) {
  useTitle(`Chamado #${id}`);
  const user = useUser();
  const load = useCallback(async () => {
    const [ticket, comments] = await Promise.all([
      api.getTicket(id),
      api.listComments(id),
    ]);
    return { ticket, comments };
  }, [id]);
  const { data, error, reload } = useLoad(load);

  if (error instanceof ApiError && [404, 422].includes(error.status)) {
    return <NotFoundPage />;
  }
  if (!data) return <LoadState error={error} onRetry={reload} />;

  const { ticket, comments } = data;
  return (
    <>
      <p className="back">
        <Link to="/chamados">Voltar aos chamados</Link>
      </p>
      <div className="ticket-head">
        <h1>
          <span className="row-id">#{ticket.id}</span> {ticket.title}
        </h1>
        <StatusBadge status={ticket.status} />
      </div>
      {error !== null && <Alert message={errorText(error)} />}

      <div className="ticket">
        <section className="conversation" aria-label="Conversa">
          <Message
            author={ticket.requester}
            date={ticket.created_at}
            body={ticket.description}
          />
          {comments.map((comment) => (
            <Message
              key={comment.id}
              author={comment.author}
              date={comment.created_at}
              body={comment.body}
            />
          ))}
          {ticket.status === "closed" ? (
            <p className="notice">
              {user.role === "customer"
                ? "Este chamado foi fechado. Se o problema continuar, abra outro chamado."
                : "Este chamado foi fechado. Para responder, é preciso reabri-lo."}
            </p>
          ) : (
            <ReplyForm ticketId={ticket.id} onSent={reload} />
          )}
        </section>
        <aside aria-label="Dados do chamado">
          {user.role === "customer" ? (
            <Details ticket={ticket} />
          ) : (
            <StaffPanel ticket={ticket} onChange={reload} />
          )}
        </aside>
      </div>
    </>
  );
}

function Message({
  author,
  date,
  body,
}: {
  author: Person;
  date: string;
  body: string;
}) {
  return (
    <article className={author.role === "customer" ? "message" : "message staff"}>
      <header>
        <strong>{author.name}</strong>
        <span>{ROLE[author.role]}</span>
        <time dateTime={date}>{formatDate(date)}</time>
      </header>
      {/* O React escapa o texto, então HTML digitado aparece como texto. */}
      <p>{body}</p>
    </article>
  );
}

function ReplyForm({
  ticketId,
  onSent,
}: {
  ticketId: number;
  onSent: () => Promise<void>;
}) {
  const [body, setBody] = useState("");
  const { run, pending, error } = useAction();

  function submit(event: FormEvent) {
    event.preventDefault();
    void run(async () => {
      await api.addComment(ticketId, body);
      setBody("");
      await onSent();
    });
  }

  return (
    <form className="reply" onSubmit={submit}>
      <Alert message={error} />
      <Field label="Sua resposta">
        {(props) => (
          <textarea
            {...props}
            required
            rows={4}
            maxLength={10_000}
            readOnly={pending}
            value={body}
            onChange={(event) => setBody(event.target.value)}
          />
        )}
      </Field>
      <button
        type="submit"
        className="button primary"
        disabled={pending || !body.trim()}
      >
        {pending ? "Enviando…" : "Enviar resposta"}
      </button>
    </form>
  );
}

function Details({ ticket }: { ticket: Ticket }) {
  return (
    <dl className="details">
      <dt>Responsável</dt>
      <dd>{ticket.assignee?.name ?? "Ainda sem responsável"}</dd>
      <dt>Categoria</dt>
      <dd>{CATEGORY[ticket.category]}</dd>
      <dt>Prioridade</dt>
      <dd>
        <PriorityLabel priority={ticket.priority} />
      </dd>
      <Dates ticket={ticket} />
    </dl>
  );
}

function Dates({ ticket }: { ticket: Ticket }) {
  return (
    <>
      <dt>Aberto em</dt>
      <dd>{formatDate(ticket.created_at)}</dd>
      <dt>Atualizado em</dt>
      <dd>{formatDate(ticket.updated_at)}</dd>
      {ticket.closed_at && (
        <>
          <dt>Fechado em</dt>
          <dd>{formatDate(ticket.closed_at)}</dd>
        </>
      )}
    </>
  );
}

function StaffPanel({
  ticket,
  onChange,
}: {
  ticket: Ticket;
  onChange: () => Promise<void>;
}) {
  const user = useUser();
  const { run, pending, error } = useAction();
  const isMine = ticket.assignee?.id === user.id;
  const canManage = isMine || user.role === "admin";
  const closed = ticket.status === "closed";

  // Recarrega mesmo em caso de erro: outra pessoa pode ter mudado o chamado.
  const act = (action: () => Promise<Ticket>) =>
    void run(async () => {
      try {
        await action();
      } finally {
        await onChange();
      }
    });
  const update = (changes: Parameters<typeof api.updateTicket>[1]) =>
    act(() => api.updateTicket(ticket.id, changes));

  return (
    <>
      <Alert message={error} />
      <div className="ticket-actions">
        {ticket.claimable && !isMine && (
          <button
            type="button"
            className="button primary"
            disabled={pending}
            onClick={() => act(() => api.claimTicket(ticket.id))}
          >
            Assumir chamado
          </button>
        )}
        {canManage &&
          nextSteps(ticket).map(({ label, status }) => (
            <button
              key={status}
              type="button"
              className="button"
              disabled={pending}
              onClick={() => update({ status })}
            >
              {label}
            </button>
          ))}
        {!canManage && !ticket.claimable && (
          <p className="hint">
            {ticket.assignee
              ? `Só ${ticket.assignee.name} ou um administrador pode alterar este chamado.`
              : "Só um administrador pode reabrir este chamado."}
          </p>
        )}
      </div>

      {canManage && !closed ? (
        <>
          {user.role === "admin" && (
            <AssigneeField
              ticket={ticket}
              disabled={pending}
              onAssign={(id) => act(() => api.assignTicket(ticket.id, id))}
            />
          )}
          <Field label="Prioridade">
            {(props) => (
              <select
                {...props}
                disabled={pending}
                value={ticket.priority}
                onChange={(event) =>
                  update({ priority: event.target.value as Priority })
                }
              >
                <Options labels={PRIORITY} />
              </select>
            )}
          </Field>
          <Field label="Categoria">
            {(props) => (
              <select
                {...props}
                disabled={pending}
                value={ticket.category}
                onChange={(event) =>
                  update({ category: event.target.value as Category })
                }
              >
                <Options labels={CATEGORY} />
              </select>
            )}
          </Field>
          <dl className="details">
            <Dates ticket={ticket} />
          </dl>
        </>
      ) : (
        <Details ticket={ticket} />
      )}
    </>
  );
}

/** Mudanças de status que a API aceita a partir da situação atual. */
function nextSteps(ticket: Ticket): { label: string; status: Status }[] {
  switch (ticket.status) {
    case "open":
      return [{ label: "Fechar chamado", status: "closed" }];
    case "in_progress":
      return [
        { label: "Aguardar cliente", status: "waiting_customer" },
        { label: "Fechar chamado", status: "closed" },
        { label: "Devolver à fila", status: "open" },
      ];
    case "waiting_customer":
      return [
        { label: "Retomar atendimento", status: "in_progress" },
        { label: "Fechar chamado", status: "closed" },
        { label: "Devolver à fila", status: "open" },
      ];
    case "closed":
      return [
        {
          label: "Reabrir chamado",
          status: ticket.assignee ? "in_progress" : "open",
        },
      ];
  }
}

function AssigneeField({
  ticket,
  disabled,
  onAssign,
}: {
  ticket: Ticket;
  disabled: boolean;
  onAssign: (id: number) => void;
}) {
  const { data: people, error } = useLoad(api.listAssignable);
  const { assignee } = ticket;
  const known = people?.some((person) => person.id === assignee?.id);

  return (
    <Field label="Responsável" hint={error ? errorText(error) : undefined}>
      {(props) => (
        <select
          {...props}
          disabled={disabled || !people}
          value={assignee?.id ?? ""}
          onChange={(event) => onAssign(Number(event.target.value))}
        >
          {!assignee && (
            <option value="" disabled>
              Sem responsável
            </option>
          )}
          {assignee && !known && (
            <option value={assignee.id} disabled>
              {assignee.name}
              {ticket.claimable ? " (indisponível)" : ""}
            </option>
          )}
          {people?.map((person) => (
            <option key={person.id} value={person.id}>
              {person.name}
            </option>
          ))}
        </select>
      )}
    </Field>
  );
}
