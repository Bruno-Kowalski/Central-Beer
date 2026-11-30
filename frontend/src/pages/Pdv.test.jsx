import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import api from "../api/client";
import { ADMIN, ATENDENTE, renderizar } from "../test/renderizar";
import Pdv from "./Pdv";

// A API é simulada: os testes exercitam a tela como o atendente usa (teclado, cliques, leitor).
vi.mock("../api/client", () => ({ default: { get: vi.fn(), post: vi.fn() } }));

const PILSEN = {
  id: 1, nome: "Cerveja Pilsen Lata", codigo_interno: "CERV-001", apresentacao: "lata 350 ml",
  codigo_barras: "2000000000011", preco_unitario_centavos: 450, unidades_por_caixa: 12, estoque_atual_unidades: 120,
};
const REFRIGERANTE = {
  id: 3, nome: "Refrigerante Cola Lata", codigo_interno: "REFR-001", apresentacao: "lata 350 ml",
  codigo_barras: "2000000000035", preco_unitario_centavos: 500, unidades_por_caixa: 12, estoque_atual_unidades: 96,
};
const PRODUTOS = [PILSEN, REFRIGERANTE];
const BUSCA = "Produto (nome, código ou código de barras)";

function simularApi({ caixaAberto = true } = {}) {
  api.get.mockImplementation(async (url, config) => {
    if (url === "/caixas/atual/") {
      if (!caixaAberto) throw { response: { status: 404, data: { detail: "Nenhum caixa aberto." } } };
      return { data: { id: 2, status: "ABERTO" } };
    }
    if (url === "/produtos/") {
      const termo = config.params.busca.toLowerCase();
      return { data: { results: PRODUTOS.filter((p) => p.nome.toLowerCase().includes(termo)) } };
    }
    if (url.startsWith("/produtos/codigo-barras/")) {
      const produto = PRODUTOS.find((p) => url.includes(p.codigo_barras));
      if (!produto) throw { response: { status: 404, data: { detail: "Não encontrado." } } };
      return { data: produto };
    }
    throw new Error(`GET inesperado: ${url}`);
  });
}

async function abrirPdv(usuario = ATENDENTE) {
  const usuarioEvento = userEvent.setup();
  renderizar(<Pdv />, { usuario, rota: "/pdv" });
  const busca = await screen.findByLabelText(BUSCA);
  return { usuario: usuarioEvento, busca };
}

/** Lê o corpo enviado na finalização (POST /vendas/). */
const corpoDaVendaEnviada = () => api.post.mock.calls.find(([url]) => url === "/vendas/")[1];

describe("PDV", () => {
  beforeEach(() => simularApi());

  it("sem caixa aberto, bloqueia a venda e orienta abrir o caixa", async () => {
    simularApi({ caixaAberto: false });
    renderizar(<Pdv />, { usuario: ATENDENTE, rota: "/pdv" });
    expect(await screen.findByText("Abra o caixa para registrar vendas.")).toBeInTheDocument();
    expect(screen.queryByLabelText(BUSCA)).not.toBeInTheDocument();
  });

  it("venda completa: leitor + busca por caixa + dinheiro com troco, só pelo teclado", async () => {
    api.post.mockResolvedValue({ data: { id: 7, troco_centavos: 4100 }, status: 201 });
    const { usuario, busca } = await abrirPdv();

    // Leitor de código de barras: digita o código e Enter adiciona 1 unidade.
    await usuario.type(busca, "2000000000035{Enter}");
    expect(await screen.findByText("Refrigerante Cola Lata adicionado (unidade).")).toBeInTheDocument();

    // Busca por nome e adiciona uma caixa fechada (12 un. × R$ 4,50).
    await usuario.type(busca, "pilsen");
    await usuario.click(await screen.findByRole("button", { name: "+ Caixa (12)" }));
    expect(screen.getAllByText("R$ 59,00").length).toBeGreaterThan(0);

    // F6 = Dinheiro; o valor vazio paga o restante; recebe R$ 100,00.
    await usuario.keyboard("{F6}");
    await usuario.type(screen.getByLabelText("Recebido"), "100,00");
    await usuario.click(screen.getByRole("button", { name: /Lançar Dinheiro/ }));
    expect(screen.getByText("Troco: R$ 41,00")).toBeInTheDocument();

    // F10 finaliza.
    await usuario.keyboard("{F10}");
    expect(await screen.findByText("Venda #7 registrada · troco R$ 41,00.")).toBeInTheDocument();

    const corpo = corpoDaVendaEnviada();
    expect(corpo.itens).toEqual([
      { produto_id: 3, modo_venda: "UNIDADE", quantidade: 1 },
      { produto_id: 1, modo_venda: "CAIXA", quantidade: 1 },
    ]);
    expect(corpo.pagamentos).toEqual([{ forma: "DINHEIRO", valor_aplicado_centavos: 5900, valor_recebido_centavos: 10000 }]);
    expect(corpo.operacao_uid).toMatch(/^[0-9a-f-]{36}$/);
    expect(JSON.stringify(corpo)).not.toMatch(/total|preco/); // o servidor recalcula tudo

    // Finalizou, acabou: carrinho vazio e cursor de volta na busca.
    expect(screen.getByText("O carrinho está vazio. Busque um produto para começar.")).toBeInTheDocument();
    expect(screen.getByLabelText(BUSCA)).toHaveFocus();
  });

  it("código de barras desconhecido avisa sem adicionar nada", async () => {
    const { usuario, busca } = await abrirPdv();
    await usuario.type(busca, "7899999999999{Enter}");
    expect(await screen.findByText("Nenhum produto ativo com este código de barras.")).toBeInTheDocument();
    expect(screen.getByText("O carrinho está vazio. Busque um produto para começar.")).toBeInTheDocument();
  });

  it("finalizar só libera quando o pagamento cobre o total", async () => {
    const { usuario, busca } = await abrirPdv();
    await usuario.type(busca, "2000000000011{Enter}");
    const finalizar = await screen.findByRole("button", { name: "Finalizar venda (F10)" });
    expect(finalizar).toBeDisabled();

    await usuario.keyboard("{F7}"); // PIX
    await usuario.click(screen.getByRole("button", { name: /Lançar PIX/ }));
    expect(finalizar).toBeEnabled();
  });

  it("queda de rede: tentar de novo reaproveita o mesmo operacao_uid (sem venda duplicada)", async () => {
    api.post
      .mockRejectedValueOnce(Object.assign(new Error("Network Error"), { code: "ERR_NETWORK" }))
      .mockResolvedValueOnce({ data: { id: 8, troco_centavos: 0 }, status: 201 });
    const { usuario, busca } = await abrirPdv();

    await usuario.type(busca, "2000000000011{Enter}");
    await usuario.keyboard("{F7}");
    await usuario.click(await screen.findByRole("button", { name: /Lançar PIX/ }));

    await usuario.click(screen.getByRole("button", { name: "Finalizar venda (F10)" }));
    expect(await screen.findByText(/Pode finalizar de novo com segurança/)).toBeInTheDocument();

    await usuario.click(screen.getByRole("button", { name: "Finalizar venda (F10)" }));
    expect(await screen.findByText("Venda #8 registrada.")).toBeInTheDocument();

    const [primeira, segunda] = api.post.mock.calls.filter(([url]) => url === "/vendas/").map(([, corpo]) => corpo);
    expect(segunda.operacao_uid).toBe(primeira.operacao_uid);
  });

  it("F2 volta o cursor para a busca de produtos", async () => {
    const { usuario, busca } = await abrirPdv();
    await usuario.type(busca, "2000000000011{Enter}");
    await usuario.click(await screen.findByRole("button", { name: "Aumentar" }));
    expect(busca).not.toHaveFocus();

    await usuario.keyboard("{F2}");
    expect(busca).toHaveFocus();
  });

  it("desconto do atendente exige usuário e senha de um administrador", async () => {
    const { usuario, busca } = await abrirPdv(ATENDENTE);
    await usuario.type(busca, "2000000000035{Enter}");
    await usuario.click(await screen.findByRole("button", { name: "Desconto (requer administrador)" }));
    expect(screen.getByLabelText("Usuário do admin")).toBeInTheDocument();
    expect(screen.getByLabelText("Senha do admin")).toBeInTheDocument();
  });

  it("desconto autorizado entra no total e a autorização assinada vai na venda", async () => {
    api.post.mockImplementation(async (url) => {
      if (url === "/vendas/autorizar-desconto/") {
        return { data: { autorizacao: "assinatura-do-servidor", autorizador: { id: 1, nome: "Admin Teste" } } };
      }
      return { data: { id: 9, troco_centavos: 0 }, status: 201 };
    });
    const { usuario, busca } = await abrirPdv(ADMIN);
    await usuario.type(busca, "2000000000035{Enter}"); // R$ 5,00

    await usuario.click(await screen.findByRole("button", { name: "Desconto (requer administrador)" }));
    expect(screen.queryByLabelText("Senha do admin")).not.toBeInTheDocument(); // admin autoriza o próprio
    await usuario.click(screen.getByRole("button", { name: "Em %" }));
    await usuario.type(screen.getByLabelText("Percentual"), "10");
    await usuario.type(screen.getByLabelText("Motivo"), "Cliente fiel");
    await usuario.click(screen.getByRole("button", { name: "Autorizar desconto" }));

    expect(await screen.findByText("Desconto de 10%")).toBeInTheDocument();
    expect(screen.getAllByText("R$ 4,50").length).toBeGreaterThan(0);
    expect(api.post).toHaveBeenCalledWith("/vendas/autorizar-desconto/", { tipo: "PERCENTUAL", valor: 1000, motivo: "Cliente fiel" });

    await usuario.keyboard("{F7}");
    await usuario.click(screen.getByRole("button", { name: /Lançar PIX/ }));
    await usuario.keyboard("{F10}");
    expect(await screen.findByText("Venda #9 registrada.")).toBeInTheDocument();

    expect(corpoDaVendaEnviada().desconto).toEqual({
      tipo: "PERCENTUAL", valor: 1000, motivo: "Cliente fiel", autorizacao: "assinatura-do-servidor",
    });
    expect(corpoDaVendaEnviada().pagamentos).toEqual([{ forma: "PIX", valor_aplicado_centavos: 450 }]);
  });
});
