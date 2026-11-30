/**
 * Cálculos do PDV (carrinho e pagamentos), sem React, em centavos inteiros.
 * São só uma prévia para o atendente: o servidor recalcula tudo na finalização.
 */

export const MODO_UNIDADE = "UNIDADE";
export const MODO_CAIXA = "CAIXA";

export const chaveItem = (produtoId, modo) => `${produtoId}:${modo}`;

/** Dados do produto que o carrinho precisa (cópia, para não depender da busca). */
export function resumoProduto(produto) {
  return {
    id: produto.id,
    nome: produto.nome,
    codigo_interno: produto.codigo_interno,
    apresentacao: produto.apresentacao || "",
    preco_unitario_centavos: produto.preco_unitario_centavos,
    unidades_por_caixa: produto.unidades_por_caixa,
    estoque_atual_unidades: produto.estoque_atual_unidades,
  };
}

export function unidadesDoItem(item) {
  return item.quantidade * (item.modo === MODO_CAIXA ? item.produto.unidades_por_caixa : 1);
}

export function subtotalDoItem(item) {
  return unidadesDoItem(item) * item.produto.preco_unitario_centavos;
}

export function totalDoCarrinho(carrinho) {
  return carrinho.reduce((soma, item) => soma + subtotalDoItem(item), 0);
}

/** Soma o item ao carrinho (mesmo produto + mesmo modo acumulam a quantidade). */
export function adicionarAoCarrinho(carrinho, produto, modo = MODO_UNIDADE, quantidade = 1) {
  const chave = chaveItem(produto.id, modo);
  const existente = carrinho.find((item) => item.chave === chave);
  if (existente) {
    return carrinho.map((item) => (item.chave === chave ? { ...item, quantidade: item.quantidade + quantidade } : item));
  }
  return [...carrinho, { chave, produto: resumoProduto(produto), modo, quantidade }];
}

export function alterarQuantidade(carrinho, chave, quantidade) {
  if (!Number.isInteger(quantidade) || quantidade <= 0) return carrinho.filter((item) => item.chave !== chave);
  return carrinho.map((item) => (item.chave === chave ? { ...item, quantidade } : item));
}

/** Unidades pedidas de cada produto, somando unidade + caixa. */
export function unidadesPorProduto(carrinho) {
  const mapa = new Map();
  for (const item of carrinho) mapa.set(item.produto.id, (mapa.get(item.produto.id) || 0) + unidadesDoItem(item));
  return mapa;
}

/** Produtos cujo total pedido passa do estoque conhecido no momento da busca. */
export function produtosSemEstoque(carrinho) {
  const pedidos = unidadesPorProduto(carrinho);
  const vistos = new Set();
  return carrinho
    .filter((item) => {
      if (vistos.has(item.produto.id)) return false;
      vistos.add(item.produto.id);
      return pedidos.get(item.produto.id) > item.produto.estoque_atual_unidades;
    })
    .map((item) => item.produto.id);
}

// --- Pagamentos --------------------------------------------------------------

export function totalPago(pagamentos) {
  return pagamentos.reduce((soma, p) => soma + p.valor_aplicado_centavos, 0);
}

export function faltaPagar(total, pagamentos) {
  return total - totalPago(pagamentos);
}

export function trocoDe(pagamento) {
  return pagamento.forma === "DINHEIRO" && pagamento.valor_recebido_centavos
    ? pagamento.valor_recebido_centavos - pagamento.valor_aplicado_centavos
    : 0;
}

export function trocoTotal(pagamentos) {
  return pagamentos.reduce((soma, p) => soma + trocoDe(p), 0);
}

/**
 * Valida um pagamento a lançar. Devolve { erro } ou { pagamento }.
 * Em dinheiro, o cliente pode entregar mais que o aplicado (gera troco);
 * o aplicado nunca passa do que falta pagar.
 */
export function montarPagamento({ forma, aplicado, recebido }, falta) {
  if (falta <= 0) return { erro: "A venda já está totalmente paga." };
  if (aplicado === null || aplicado === undefined || aplicado <= 0) return { erro: "Informe um valor maior que zero." };
  if (aplicado > falta) {
    return {
      erro: forma === "DINHEIRO"
        ? "O valor aplicado passa do que falta pagar. Para dar troco, informe o valor recebido do cliente."
        : "O valor passa do que falta pagar.",
    };
  }
  if (forma !== "DINHEIRO") return { pagamento: { forma, valor_aplicado_centavos: aplicado } };

  const valorRecebido = recebido ?? aplicado;
  if (valorRecebido < aplicado) return { erro: "O valor recebido não pode ser menor que o valor aplicado." };
  return { pagamento: { forma, valor_aplicado_centavos: aplicado, valor_recebido_centavos: valorRecebido } };
}

/** Corpo do POST /vendas/. Totais e troco não são enviados: o servidor calcula. */
// --- Desconto (mesmas regras do servidor) ---------------------------------------

export const DESCONTO_VALOR = "VALOR";
export const DESCONTO_PERCENTUAL = "PERCENTUAL";

/**
 * Desconto em centavos sobre o subtotal. `desconto.valor` é centavos (VALOR) ou
 * centésimos de ponto percentual (PERCENTUAL, 1000 = 10%), arredondado ao centavo
 * mais próximo — igual ao servidor, que é quem decide.
 */
export function calcularDesconto(subtotal, desconto) {
  if (!desconto) return 0;
  if (desconto.tipo === DESCONTO_PERCENTUAL) return Math.floor((subtotal * desconto.valor + 5000) / 10000);
  return desconto.valor;
}

/** "10" → 1000; "7,5" → 750; "12,25%" → 1225. Null se inválido (precisa ser > 0 e < 100, até 2 casas). */
export function paraPercentual(texto) {
  const limpo = String(texto ?? "").replace("%", "").trim().replace(",", ".");
  if (!/^\d{1,2}(\.\d{1,2})?$/.test(limpo)) return null;
  const [inteiro, fracao = ""] = limpo.split(".");
  const valor = Number(inteiro) * 100 + Number(fracao.padEnd(2, "0"));
  return valor > 0 && valor < 10000 ? valor : null;
}

/** Desconto que não pode ser usado com o carrinho atual (zera a venda ou arredonda para 0). */
export function descontoInvalido(subtotal, desconto) {
  if (!desconto) return "";
  const centavos = calcularDesconto(subtotal, desconto);
  if (centavos <= 0) return "O desconto arredondado ficou em R$ 0,00.";
  if (centavos >= subtotal) return "O desconto não pode zerar a venda.";
  return "";
}

export function corpoDaVenda(operacaoUid, carrinho, pagamentos, desconto = null) {
  return {
    operacao_uid: operacaoUid,
    ...(desconto && {
      desconto: { tipo: desconto.tipo, valor: desconto.valor, motivo: desconto.motivo, autorizacao: desconto.autorizacao },
    }),
    itens: carrinho.map((item) => ({ produto_id: item.produto.id, modo_venda: item.modo, quantidade: item.quantidade })),
    pagamentos: pagamentos.map(({ forma, valor_aplicado_centavos, valor_recebido_centavos }) =>
      forma === "DINHEIRO"
        ? { forma, valor_aplicado_centavos, valor_recebido_centavos }
        : { forma, valor_aplicado_centavos },
    ),
  };
}

/** Código de barras: só dígitos, de 8 a 14 (EAN-8, EAN-13, GTIN-14). */
export function pareceCodigoDeBarras(texto) {
  return /^\d{8,14}$/.test(texto.trim());
}
