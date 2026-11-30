import { describe, expect, it } from "vitest";

import {
  DESCONTO_PERCENTUAL,
  DESCONTO_VALOR,
  MODO_CAIXA,
  MODO_UNIDADE,
  adicionarAoCarrinho,
  alterarQuantidade,
  calcularDesconto,
  corpoDaVenda,
  descontoInvalido,
  faltaPagar,
  montarPagamento,
  paraPercentual,
  pareceCodigoDeBarras,
  produtosSemEstoque,
  totalDoCarrinho,
  trocoTotal,
} from "./pdv";

const PILSEN = {
  id: 1, nome: "Cerveja Pilsen Lata", codigo_interno: "CERV-001", preco_unitario_centavos: 450,
  unidades_por_caixa: 12, estoque_atual_unidades: 20,
};
const AGUA = {
  id: 2, nome: "Água Mineral", codigo_interno: "AGUA-001", preco_unitario_centavos: 250,
  unidades_por_caixa: 12, estoque_atual_unidades: 100,
};

describe("carrinho", () => {
  it("converte caixa em unidades no subtotal", () => {
    const carrinho = adicionarAoCarrinho([], PILSEN, MODO_CAIXA);
    expect(totalDoCarrinho(carrinho)).toBe(12 * 450);
  });

  it("acumula o mesmo produto no mesmo modo e separa unidade de caixa", () => {
    let carrinho = adicionarAoCarrinho([], PILSEN, MODO_UNIDADE);
    carrinho = adicionarAoCarrinho(carrinho, PILSEN, MODO_UNIDADE);
    carrinho = adicionarAoCarrinho(carrinho, PILSEN, MODO_CAIXA);
    expect(carrinho).toHaveLength(2);
    expect(carrinho[0].quantidade).toBe(2);
    expect(totalDoCarrinho(carrinho)).toBe(14 * 450);
  });

  it("quantidade zero ou inválida remove o item", () => {
    const carrinho = adicionarAoCarrinho([], AGUA);
    expect(alterarQuantidade(carrinho, carrinho[0].chave, 0)).toEqual([]);
    expect(alterarQuantidade(carrinho, carrinho[0].chave, 1.5)).toEqual([]);
  });

  it("aponta produto cujo total pedido (unidade + caixa) passa do estoque", () => {
    let carrinho = adicionarAoCarrinho([], PILSEN, MODO_CAIXA); // 12 un.
    expect(produtosSemEstoque(carrinho)).toEqual([]);
    carrinho = adicionarAoCarrinho(carrinho, PILSEN, MODO_UNIDADE, 9); // 21 > 20
    expect(produtosSemEstoque(carrinho)).toEqual([PILSEN.id]);
  });
});

describe("pagamentos", () => {
  it("dinheiro sem valor recebido assume o valor exato, sem troco", () => {
    const { pagamento } = montarPagamento({ forma: "DINHEIRO", aplicado: 3000 }, 3000);
    expect(pagamento).toEqual({ forma: "DINHEIRO", valor_aplicado_centavos: 3000, valor_recebido_centavos: 3000 });
    expect(trocoTotal([pagamento])).toBe(0);
  });

  it("calcula o troco de cada pagamento em dinheiro", () => {
    const a = montarPagamento({ forma: "DINHEIRO", aplicado: 3000, recebido: 5000 }, 6400).pagamento;
    const b = montarPagamento({ forma: "DINHEIRO", aplicado: 3400, recebido: 3500 }, 3400).pagamento;
    expect(trocoTotal([a, b])).toBe(2100);
  });

  it("recusa valor acima do que falta, recebido menor que o aplicado e venda já paga", () => {
    expect(montarPagamento({ forma: "PIX", aplicado: 5000 }, 4000).erro).toMatch(/passa do que falta/);
    expect(montarPagamento({ forma: "DINHEIRO", aplicado: 3000, recebido: 2000 }, 3000).erro).toMatch(/menor/);
    expect(montarPagamento({ forma: "PIX", aplicado: 100 }, 0).erro).toMatch(/totalmente paga/);
  });

  it("aceita repetir a forma de pagamento até zerar", () => {
    const pagamentos = [
      { forma: "CREDITO", valor_aplicado_centavos: 4000 },
      { forma: "CREDITO", valor_aplicado_centavos: 2400 },
    ];
    expect(faltaPagar(6400, pagamentos)).toBe(0);
  });
});

describe("desconto (mesmas regras do servidor)", () => {
  it("percentual arredonda ao centavo mais próximo", () => {
    expect(calcularDesconto(18060, { tipo: DESCONTO_PERCENTUAL, valor: 1000 })).toBe(1806);
    expect(calcularDesconto(105, { tipo: DESCONTO_PERCENTUAL, valor: 1000 })).toBe(11); // 10,5 → 11
  });

  it("converte o texto do percentual em centésimos", () => {
    expect(paraPercentual("10")).toBe(1000);
    expect(paraPercentual("7,5")).toBe(750);
    expect(paraPercentual("12,25%")).toBe(1225);
    expect(paraPercentual("100")).toBeNull();
    expect(paraPercentual("abc")).toBeNull();
  });

  it("não permite desconto que zera a venda ou arredonda para zero", () => {
    expect(descontoInvalido(1000, { tipo: DESCONTO_VALOR, valor: 1000 })).toMatch(/zerar/);
    expect(descontoInvalido(10, { tipo: DESCONTO_PERCENTUAL, valor: 100 })).toMatch(/R\$ 0,00/);
    expect(descontoInvalido(1000, { tipo: DESCONTO_VALOR, valor: 100 })).toBe("");
  });
});

describe("corpo da venda", () => {
  it("não envia preços nem totais: o servidor recalcula", () => {
    const carrinho = adicionarAoCarrinho(adicionarAoCarrinho([], PILSEN, MODO_CAIXA), AGUA);
    const pagamentos = [
      { forma: "PIX", valor_aplicado_centavos: 1000 },
      { forma: "DINHEIRO", valor_aplicado_centavos: 4650, valor_recebido_centavos: 5000 },
    ];
    const corpo = corpoDaVenda("uid-1", carrinho, pagamentos);
    expect(corpo).toEqual({
      operacao_uid: "uid-1",
      itens: [
        { produto_id: 1, modo_venda: "CAIXA", quantidade: 1 },
        { produto_id: 2, modo_venda: "UNIDADE", quantidade: 1 },
      ],
      pagamentos: [
        { forma: "PIX", valor_aplicado_centavos: 1000 },
        { forma: "DINHEIRO", valor_aplicado_centavos: 4650, valor_recebido_centavos: 5000 },
      ],
    });
    expect(JSON.stringify(corpo)).not.toMatch(/total|preco/);
  });

  it("inclui o desconto com a autorização assinada", () => {
    const desconto = { tipo: DESCONTO_PERCENTUAL, valor: 1000, motivo: "Cliente fiel", autorizacao: "abc:123", autorizador: "Admin" };
    const corpo = corpoDaVenda("uid-2", adicionarAoCarrinho([], AGUA), [], desconto);
    expect(corpo.desconto).toEqual({ tipo: "PERCENTUAL", valor: 1000, motivo: "Cliente fiel", autorizacao: "abc:123" });
  });
});

it("reconhece códigos de barras de 8 a 14 dígitos", () => {
  expect(pareceCodigoDeBarras("2000000000011")).toBe(true);
  expect(pareceCodigoDeBarras("12345678")).toBe(true);
  expect(pareceCodigoDeBarras("1234567")).toBe(false);
  expect(pareceCodigoDeBarras("CERV-001")).toBe(false);
});
