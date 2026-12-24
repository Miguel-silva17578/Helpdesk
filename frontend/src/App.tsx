import { Navigate, Outlet, Route, Routes, useLocation } from "react-router";
import { useAuth, useUser } from "./auth";
import { Layout } from "./Layout";
import { ChangePasswordPage } from "./pages/ChangePassword";
import { LoginPage } from "./pages/Login";
import { NewTicketPage } from "./pages/NewTicket";
import { NotFoundPage } from "./pages/NotFound";
import { TicketDetailPage } from "./pages/TicketDetail";
import { TicketListPage } from "./pages/TicketList";
import { UserDetailPage } from "./pages/UserDetail";
import { NewUserPage } from "./pages/NewUser";
import { UserListPage } from "./pages/UserList";

/**
 * Estas verificações só escolhem o que mostrar. Quem protege os dados é a API,
 * que confere a sessão e o perfil em cada requisição.
 */
function RequireLogin() {
  const { user } = useAuth();
  const { pathname, search } = useLocation();
  if (!user) {
    return <Navigate to="/entrar" replace state={{ from: pathname + search }} />;
  }
  // A chave descarta o que estava na tela se a conta mudar em outra aba.
  return user.must_change_password ? (
    <ChangePasswordPage key={user.id} />
  ) : (
    <Layout key={user.id} />
  );
}

function RequireAdmin() {
  return useUser().role === "admin" ? <Outlet /> : <NotFoundPage />;
}

export function App() {
  return (
    <Routes>
      <Route path="/entrar" element={<LoginPage />} />
      <Route element={<RequireLogin />}>
        <Route index element={<Navigate to="/chamados" replace />} />
        <Route path="/chamados" element={<TicketListPage />} />
        <Route path="/chamados/novo" element={<NewTicketPage />} />
        <Route path="/chamados/:id" element={<TicketDetailPage />} />
        <Route path="/senha" element={<ChangePasswordPage />} />
        <Route element={<RequireAdmin />}>
          <Route path="/usuarios" element={<UserListPage />} />
          <Route path="/usuarios/novo" element={<NewUserPage />} />
          <Route path="/usuarios/:id" element={<UserDetailPage />} />
        </Route>
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
