import { useId, useState, type ReactNode } from "react";
import type { Priority, Status } from "./api";
import { errorText } from "./hooks";
import { PRIORITY, STATUS } from "./labels";

export function Alert({ message }: { message: string | null }) {
  return message ? (
    <p className="alert" role="alert">
      {message}
    </p>
  ) : null;
}

/** Aviso enquanto os dados não chegam, ou o erro com a opção de repetir. */
export function LoadState({
  error,
  onRetry,
}: {
  error: unknown;
  onRetry: () => Promise<void>;
}) {
  if (!error) return <p className="muted">Carregando…</p>;
  return (
    <div className="empty">
      <Alert message={errorText(error)} />
      <button type="button" className="button" onClick={() => void onRetry()}>
        Tentar de novo
      </button>
    </div>
  );
}

export function Field({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: string;
  children: (props: { id: string; "aria-describedby"?: string }) => ReactNode;
}) {
  const id = useId();
  const hintId = `${id}-hint`;
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {children({ id, "aria-describedby": hint ? hintId : undefined })}
      {hint && (
        <p className="hint" id={hintId}>
          {hint}
        </p>
      )}
    </div>
  );
}

export function Options({ labels }: { labels: Record<string, string> }) {
  return Object.entries(labels).map(([value, label]) => (
    <option key={value} value={value}>
      {label}
    </option>
  ));
}

export function StatusBadge({ status }: { status: Status }) {
  return <span className={`badge status-${status}`}>{STATUS[status]}</span>;
}

export function PriorityLabel({ priority }: { priority: Priority }) {
  return (
    <span className={`priority priority-${priority}`}>
      Prioridade {PRIORITY[priority].toLowerCase()}
    </span>
  );
}

export function Pagination({
  offset,
  limit,
  total,
  onChange,
}: {
  offset: number;
  limit: number;
  total: number;
  onChange: (offset: number) => void;
}) {
  if (total <= limit && offset === 0) return null;
  return (
    <nav className="pagination" aria-label="Páginas">
      <button
        type="button"
        className="button"
        disabled={offset === 0}
        onClick={() => onChange(Math.max(0, offset - limit))}
      >
        Anterior
      </button>
      <span>
        {Math.min(offset + 1, total)} a {Math.min(offset + limit, total)} de {total}
      </span>
      <button
        type="button"
        className="button"
        disabled={offset + limit >= total}
        onClick={() => onChange(offset + limit)}
      >
        Próxima
      </button>
    </nav>
  );
}

/** Mostra a senha provisória, que não poderá ser vista de novo. */
export function ProvisionalPassword({
  name,
  password,
}: {
  name: string;
  password: string;
}) {
  const [copied, setCopied] = useState(false);
  return (
    <section className="secret" role="status">
      <h2>Senha provisória de {name}</h2>
      <code>{password}</code>
      <button
        type="button"
        className="button"
        onClick={() => {
          navigator.clipboard.writeText(password).then(
            () => setCopied(true),
            () => setCopied(false),
          );
        }}
      >
        {copied ? "Copiada" : "Copiar senha"}
      </button>
      <p>
        Entregue a senha por um canal seguro. Ela não aparece de novo depois que
        você sair desta tela, e a pessoa vai trocá-la no primeiro acesso.
      </p>
    </section>
  );
}
