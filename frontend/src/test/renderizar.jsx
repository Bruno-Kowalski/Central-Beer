import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";

import { AuthContext } from "../contexts/auth-context";

export const ADMIN = { id: 1, username: "admin.teste", nome: "Admin Teste", perfil: "ADMINISTRADOR" };
export const ATENDENTE = { id: 2, username: "atendente.teste", nome: "Atendente Teste", perfil: "ATENDENTE" };

/**
 * Renderiza a tela com uma sessão simulada (sem chamar a API de login) e um roteador em memória.
 * `auth` sobrescreve qualquer campo do contexto (ex.: { login: vi.fn() }).
 */
export function renderizar(ui, { usuario = null, rota = "/", auth = {} } = {}) {
  const contexto = {
    usuario,
    carregando: false,
    sessaoExpirada: false,
    ehAdmin: usuario?.perfil === "ADMINISTRADOR",
    login: vi.fn(),
    logout: vi.fn(),
    ...auth,
  };
  const resultado = render(
    <AuthContext.Provider value={contexto}>
      <MemoryRouter initialEntries={[rota]}>{ui}</MemoryRouter>
    </AuthContext.Provider>,
  );
  return { ...resultado, contexto };
}
