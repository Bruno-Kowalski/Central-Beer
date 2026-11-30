/** Formas de pagamento aceitas pela API, na ordem de exibição. */
export const FORMAS = [
  { valor: "DINHEIRO", nome: "Dinheiro" },
  { valor: "PIX", nome: "PIX" },
  { valor: "DEBITO", nome: "Débito" },
  { valor: "CREDITO", nome: "Crédito" },
];

export const NOME_FORMA = Object.fromEntries(FORMAS.map((f) => [f.valor, f.nome]));
