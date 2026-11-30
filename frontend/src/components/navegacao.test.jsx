import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { describe, expect, it } from "vitest";

import { ADMIN, ATENDENTE, renderizar } from "../test/renderizar";
import Layout from "./Layout";
import ProtectedRoute from "./ProtectedRoute";

/** Mesma estrutura do App.jsx: rotas protegidas e um bloco só de administradores. */
const arvore = (
  <Routes>
    <Route path="/login" element={<p>Tela de login</p>} />
    <Route element={<ProtectedRoute />}>
      <Route element={<Layout />}>
        <Route index element={<p>Conteúdo do painel</p>} />
        <Route path="/pdv" element={<p>Conteúdo do PDV</p>} />
        <Route element={<ProtectedRoute somenteAdmin />}>
          <Route path="/usuarios" element={<p>Gestão de usuários</p>} />
        </Route>
      </Route>
    </Route>
  </Routes>
);

describe("rotas protegidas", () => {
  it("sem sessão, qualquer tela leva ao login", () => {
    renderizar(arvore, { rota: "/pdv" });
    expect(screen.getByText("Tela de login")).toBeInTheDocument();
    expect(screen.queryByText("Conteúdo do PDV")).not.toBeInTheDocument();
  });

  it("enquanto restaura a sessão, mostra o carregamento", () => {
    renderizar(arvore, { rota: "/", auth: { carregando: true } });
    expect(screen.getByText("Verificando sua sessão...")).toBeInTheDocument();
  });

  it("atendente não abre tela de administrador", () => {
    renderizar(arvore, { usuario: ATENDENTE, rota: "/usuarios" });
    expect(screen.getByRole("heading", { name: "Esta área é exclusiva para administradores." })).toBeInTheDocument();
    expect(screen.queryByText("Gestão de usuários")).not.toBeInTheDocument();
  });

  it("administrador abre a tela de administrador", () => {
    renderizar(arvore, { usuario: ADMIN, rota: "/usuarios" });
    expect(screen.getByText("Gestão de usuários")).toBeInTheDocument();
  });
});

describe("menu lateral", () => {
  const itensDoMenu = () =>
    within(screen.getByRole("complementary", { name: "Menu principal" }))
      .getAllByRole("link")
      .map((link) => link.textContent.replace(/^\d+/, "").trim());

  it("atendente não vê Relatórios nem Usuários", () => {
    renderizar(arvore, { usuario: ATENDENTE, rota: "/" });
    const itens = itensDoMenu();
    expect(itens).toEqual(expect.arrayContaining(["Visão geral", "PDV", "Produtos", "Caixa", "Vendas", "Notas fiscais"]));
    expect(itens).not.toContain("Relatórios");
    expect(itens).not.toContain("Usuários");
  });

  it("administrador vê todos os módulos", () => {
    renderizar(arvore, { usuario: ADMIN, rota: "/" });
    expect(itensDoMenu()).toEqual(expect.arrayContaining(["Relatórios", "Usuários"]));
  });

  it("mostra nome e perfil e encerra a sessão em Sair", async () => {
    const { contexto } = renderizar(arvore, { usuario: ADMIN, rota: "/" });
    expect(screen.getByText("Admin Teste")).toBeInTheDocument();
    expect(screen.getByText("Administrador")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Sair" }));
    expect(contexto.logout).toHaveBeenCalledOnce();
    expect(await screen.findByText("Tela de login")).toBeInTheDocument();
  });
});
