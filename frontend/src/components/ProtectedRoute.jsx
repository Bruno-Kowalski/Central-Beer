import { Navigate, Outlet, useLocation } from "react-router-dom";

import { useAuth } from "../hooks/useAuth";
import AcessoNegado from "../pages/AcessoNegado";
import TelaCarregando from "./TelaCarregando";

/**
 * Exige usuário logado. Com `somenteAdmin`, exige perfil de administrador.
 * É só conforto de navegação: o servidor sempre valida a permissão de novo.
 */
export default function ProtectedRoute({ somenteAdmin = false }) {
  const { usuario, carregando, ehAdmin } = useAuth();
  const location = useLocation();

  if (carregando) return <TelaCarregando mensagem="Verificando sua sessão..." />;
  if (!usuario) return <Navigate to="/login" replace state={{ de: location }} />;
  if (somenteAdmin && !ehAdmin) return <AcessoNegado />;
  return <Outlet />;
}
