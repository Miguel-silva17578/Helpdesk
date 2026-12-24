import { NavLink, Outlet } from "react-router";
import { useAuth, useUser } from "./auth";
import { Alert } from "./components";
import { useAction } from "./hooks";
import { ROLE } from "./labels";

export function Layout() {
  const { logout } = useAuth();
  const user = useUser();
  const { run, pending, error } = useAction();

  return (
    <>
      <a className="skip" href="#conteudo">
        Ir para o conteúdo
      </a>
      <header className="topbar">
        <div className="topbar-inner">
          <span className="brand">Helpdesk</span>
          <nav aria-label="Principal">
            <NavLink to="/chamados">Chamados</NavLink>
            {user.role === "admin" && <NavLink to="/usuarios">Usuários</NavLink>}
          </nav>
          <div className="account">
            <NavLink to="/senha" title="Trocar a senha">
              {user.name} <span className="account-role">{ROLE[user.role]}</span>
            </NavLink>
            <button type="button" disabled={pending} onClick={() => void run(logout)}>
              Sair
            </button>
          </div>
        </div>
      </header>
      <main id="conteudo" className="page" tabIndex={-1}>
        <Alert message={error} />
        <Outlet />
      </main>
    </>
  );
}
