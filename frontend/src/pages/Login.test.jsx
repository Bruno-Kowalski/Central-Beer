import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { verificarServidor } from "../api/auth";
import { ADMIN, renderizar } from "../test/renderizar";
import Login from "./Login";

vi.mock("../api/auth", () => ({ verificarServidor: vi.fn() }));

const arvore = (
  <Routes>
    <Route path="/login" element={<Login />} />
    <Route path="/" element={<p>Painel aberto</p>} />
    <Route path="/vendas" element={<p>Tela de vendas</p>} />
  </Routes>
);

describe("tela de login", () => {
  beforeEach(() => verificarServidor.mockResolvedValue(true));

  it("acorda o servidor ao abrir e mostra que ele está disponível", async () => {
    renderizar(arvore, { rota: "/login" });
    expect(screen.getByText("Conectando ao servidor...")).toBeInTheDocument();
    expect(await screen.findByText("Servidor disponível")).toBeInTheDocument();
    expect(verificarServidor).toHaveBeenCalledOnce();
  });

  it("avisa quando o servidor não responde", async () => {
    verificarServidor.mockResolvedValue(false);
    renderizar(arvore, { rota: "/login" });
    expect(await screen.findByText("Servidor indisponível no momento")).toBeInTheDocument();
  });

  it("pede usuário e senha antes de enviar", async () => {
    const { contexto } = renderizar(arvore, { rota: "/login" });
    await userEvent.click(screen.getByRole("button", { name: "Entrar" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Informe usuário e senha.");
    expect(contexto.login).not.toHaveBeenCalled();
  });

  it("senha errada mostra o erro e limpa a senha", async () => {
    const login = vi.fn().mockRejectedValue({ response: { status: 401 } });
    renderizar(arvore, { rota: "/login", auth: { login } });

    await userEvent.type(screen.getByLabelText("Usuário"), " admin.teste ");
    await userEvent.type(screen.getByLabelText("Senha"), "errada");
    await userEvent.click(screen.getByRole("button", { name: "Entrar" }));

    expect(login).toHaveBeenCalledWith("admin.teste", "errada"); // usuário sem espaços
    expect(await screen.findByRole("alert")).toHaveTextContent("Usuário ou senha inválidos, ou usuário inativo.");
    expect(screen.getByLabelText("Senha")).toHaveValue("");
  });

  it("mostrar senha alterna o tipo do campo", async () => {
    renderizar(arvore, { rota: "/login" });
    const senha = screen.getByLabelText("Senha");
    expect(senha).toHaveAttribute("type", "password");
    await userEvent.click(screen.getByRole("button", { name: "Mostrar senha" }));
    expect(senha).toHaveAttribute("type", "text");
  });

  it("depois do login volta para a tela de onde o usuário veio", async () => {
    const login = vi.fn().mockResolvedValue(ADMIN);
    renderizar(
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/vendas" element={<p>Tela de vendas</p>} />
      </Routes>,
      { rota: { pathname: "/login", state: { de: { pathname: "/vendas" } } }, auth: { login } },
    );

    await userEvent.type(screen.getByLabelText("Usuário"), "admin.teste");
    await userEvent.type(screen.getByLabelText("Senha"), "certa");
    await userEvent.click(screen.getByRole("button", { name: "Entrar" }));

    expect(await screen.findByText("Tela de vendas")).toBeInTheDocument();
  });

  it("usuário já logado não vê o login", () => {
    renderizar(arvore, { usuario: ADMIN, rota: "/login" });
    expect(screen.getByText("Painel aberto")).toBeInTheDocument();
  });
});
