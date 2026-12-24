import { Link } from "react-router";
import { useTitle } from "../hooks";

export function NotFoundPage() {
  useTitle("Página não encontrada");
  return (
    <div className="empty">
      <h1>Página não encontrada</h1>
      <p>O endereço não existe ou você não tem acesso a ele.</p>
      <Link to="/chamados">Ver os chamados</Link>
    </div>
  );
}
