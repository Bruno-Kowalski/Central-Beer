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

/** Situação da NFC-e (NotaFiscal.Status) e a cor do selo. */
export const STATUS_NOTA = {
  PENDENTE: { nome: "Pendente", classe: "text-bg-warning" },
  PROCESSANDO: { nome: "Processando", classe: "text-bg-warning" },
  AUTORIZADA: { nome: "Autorizada", classe: "text-bg-success" },
  REJEITADA: { nome: "Rejeitada", classe: "text-bg-danger" },
  ERRO_COMUNICACAO: { nome: "Falha de comunicação", classe: "text-bg-danger" },
  CANCELADA: { nome: "Cancelada", classe: "text-bg-secondary" },
  DESCARTADA: { nome: "Descartada", classe: "text-bg-dark border border-secondary" },
};

/** Nome e cor de um status de nota; status desconhecido não derruba a tela. */
export const statusNota = (codigo) => STATUS_NOTA[codigo] ?? { nome: codigo, classe: "text-bg-secondary" };
