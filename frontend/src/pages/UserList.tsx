import { useCallback } from "react";
import { Link, useSearchParams } from "react-router";
import { api } from "../api";
import { LoadState, Pagination } from "../components";
import { useLoad, useTitle } from "../hooks";
import { ROLE } from "../labels";

const PAGE_SIZE = 25;

export function UserListPage() {
  useTitle("Usuários");
  const [params, setParams] = useSearchParams();
  const offset = Math.max(0, Math.trunc(Number(params.get("inicio")) || 0));
  const load = useCallback(() => api.listUsers(PAGE_SIZE, offset), [offset]);
  const { data, error, reload } = useLoad(load);

  return (
    <>
      <div className="page-head">
        <h1>Usuários</h1>
        <Link className="button primary" to="/usuarios/novo">
          Criar usuário
        </Link>
      </div>
      {data ? (
        <>
          <ul className="rows">
            {data.items.map((user) => (
              <li key={user.id} className={user.is_active ? "row" : "row inactive"}>
                <div className="row-main">
                  <Link to={`/usuarios/${user.id}`}>{user.name}</Link>
                  <p className="row-meta">
                    <span>{user.email}</span>
                    {user.must_change_password && <span>Com senha provisória</span>}
                  </p>
                </div>
                <div className="row-side">
                  <span className="badge">{ROLE[user.role]}</span>
                  {!user.is_active && <span className="priority">Desativado</span>}
                </div>
              </li>
            ))}
          </ul>
          <Pagination
            offset={offset}
            limit={PAGE_SIZE}
            total={data.total}
            onChange={(value) => setParams(value ? { inicio: String(value) } : {})}
          />
        </>
      ) : (
        <LoadState error={error} onRetry={reload} />
      )}
    </>
  );
}
