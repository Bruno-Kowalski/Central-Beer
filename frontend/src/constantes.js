/** Formas de pagamento aceitas pela API, na ordem de exibição. */
export const FORMAS = [
  { valor: "DINHEIRO", nome: "Dinheiro" },
  { valor: "PIX", nome: "PIX" },
  { valor: "DEBITO", nome: "Débito" },
  { valor: "CREDITO", nome: "Crédito" },
];

export const NOME_FORMA = Object.fromEntries(FORMAS.map((f) => [f.valor, f.nome]));

/** Tipos de movimentação de estoque (MovimentacaoEstoque.Tipo). */
export const NOME_TIPO_ESTOQUE = {
  ENTRADA: "Entrada",
  VENDA: "Venda",
  AJUSTE_POSITIVO: "Ajuste positivo",
  AJUSTE_NEGATIVO: "Ajuste negativo",
  ESTORNO: "Estorno",
};

/** Tipos que somam ao saldo (os demais subtraem). */
export const TIPOS_ESTOQUE_POSITIVOS = new Set(["ENTRADA", "AJUSTE_POSITIVO", "ESTORNO"]);

export const NOME_STATUS_VENDA = { FINALIZADA: "Finalizada", CANCELADA: "Cancelada" };

/** Opções de um filtro "ativo" (o valor vazio não é enviado à API). */
export const OPCOES_ATIVO = [
  { valor: "true", nome: "Ativos" },
  { valor: "false", nome: "Inativos" },
  { valor: "", nome: "Todos" },
];
