import { useCallback } from "react";
import { Link, useSearchParams } from "react-router";
import { api, type Ticket } from "../api";
import { useUser } from "../auth";
import {
  LoadState,
  Options,
  Pagination,
  PriorityLabel,
  StatusBadge,
} from "../components";
import { useLoad, useTitle } from "../hooks";
import { CATEGORY, formatDate, PRIORITY, STATUS } from "../labels";

const PAGE_SIZE = 25;

// Nome do filtro no endereço da tela e o parâmetro correspondente na API.
const FILTERS = [
  { key: "status", param: "status", label: "Status", labels: STATUS },
  { key: "prioridade", param: "priority", label: "Prioridade", labels: PRIORITY },
  { key: "categoria", param: "category", label: "Categoria", labels: CATEGORY },
] as const;

function readOffset(params: URLSearchParams): number {
  return Math.max(0, Math.trunc(Number(params.get("inicio")) || 0));
}

/** Monta a consulta à API só com valores que ela conhece. */
function apiQuery(params: URLSearchParams, mine: boolean): string {
  const query = new URLSearchParams({
    limit: String(PAGE_SIZE),
    offset: String(readOffset(params)),
  });
  if (mine) query.set("assignee", "me");
  for (const { key, param, labels } of FILTERS) {
    const value = params.get(key);
    if (value && Object.hasOwn(labels, value)) query.set(param, value);
  }
  return query.toString();
}

export function TicketListPage() {
  useTitle("Chamados");
  const isStaff = useUser().role !== "customer";
  const [params, setParams] = useSearchParams();
  const mine = isStaff && params.get("ver") === "meus";
  const offset = readOffset(params);
  const search = apiQuery(params, mine);
  const load = useCallback(
    () => api.listTickets(new URLSearchParams(search)),
    [search],
  );
  const query = new URLSearchParams(search);
  const { data, error, reload } = useLoad(load);

  function change(key: string, value: string) {
    const next = new URLSearchParams(params);
    if (key !== "inicio") next.delete("inicio");
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next);
  }

  const filtered = mine || FILTERS.some(({ param }) => query.has(param));

  return (
    <>
      <div className="page-head">
        <h1>{isStaff ? "Chamados" : "Meus chamados"}</h1>
        <Link className="button primary" to="/chamados/novo">
          Abrir chamado
        </Link>
      </div>

      {isStaff && (
        <nav className="tabs" aria-label="Listas de chamados">
          <Tab to="/chamados" active={!filtered}>
            Todos
          </Tab>
          <Tab to="/chamados?status=open" active={!mine && query.get("status") === "open"}>
            Na fila
          </Tab>
          <Tab to="/chamados?ver=meus" active={mine}>
            Atendidos por mim
          </Tab>
        </nav>
      )}

      <div className="filters">
        {FILTERS.map(({ key, param, label, labels }) => (
          <label key={key}>
            {label}
            <select
              value={query.get(param) ?? ""}
              onChange={(event) => change(key, event.target.value)}
            >
              <option value="">Todas as opções</option>
              <Options labels={labels} />
            </select>
          </label>
        ))}
      </div>

      {data ? (
        <>
          {data.items.length ? (
            <ul className="rows">
              {data.items.map((ticket) => (
                <TicketRow key={ticket.id} ticket={ticket} isStaff={isStaff} />
              ))}
            </ul>
          ) : (
            <p className="empty">
              {filtered
                ? "Nenhum chamado com estes filtros."
                : "Nenhum chamado por aqui. Quando precisar de ajuda, abra um chamado."}
            </p>
          )}
          <Pagination
            offset={offset}
            limit={PAGE_SIZE}
            total={data.total}
            onChange={(value) => change("inicio", value ? String(value) : "")}
          />
        </>
      ) : (
        <LoadState error={error} onRetry={reload} />
      )}
    </>
  );
}

function Tab({
  to,
  active,
  children,
}: {
  to: string;
  active: boolean;
  children: string;
}) {
  return (
    <Link to={to} aria-current={active ? "page" : undefined}>
      {children}
    </Link>
  );
}

function TicketRow({ ticket, isStaff }: { ticket: Ticket; isStaff: boolean }) {
  return (
    <li className="row">
      <span className="row-id">#{ticket.id}</span>
      <div className="row-main">
        <Link to={`/chamados/${ticket.id}`}>{ticket.title}</Link>
        <p className="row-meta">
          {isStaff && <span>{ticket.requester.name}</span>}
          <span>{CATEGORY[ticket.category]}</span>
          <span>
            {ticket.assignee
              ? `Com ${ticket.assignee.name}${isStaff && ticket.claimable ? " (indisponível)" : ""}`
              : "Sem responsável"}
          </span>
          <span>Atualizado em {formatDate(ticket.updated_at)}</span>
        </p>
      </div>
      <div className="row-side">
        <StatusBadge status={ticket.status} />
        <PriorityLabel priority={ticket.priority} />
      </div>
    </li>
  );
}
