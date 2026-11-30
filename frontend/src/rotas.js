/**
 * Módulos do menu. `somenteAdmin` esconde o item para atendentes — mas a
 * permissão de verdade é sempre validada no servidor.
 */
export const MODULOS = [
  { caminho: "/pdv", nome: "PDV", codigo: "01" },
  { caminho: "/produtos", nome: "Produtos", codigo: "02" },
  { caminho: "/estoque", nome: "Estoque", codigo: "03" },
  { caminho: "/caixa", nome: "Caixa", codigo: "04" },
  { caminho: "/vendas", nome: "Vendas", codigo: "05" },
  { caminho: "/notas-fiscais", nome: "Notas fiscais", codigo: "06" },
  { caminho: "/relatorios", nome: "Relatórios", codigo: "07", somenteAdmin: true },
  { caminho: "/usuarios", nome: "Usuários", codigo: "08", somenteAdmin: true },
];

export function modulosVisiveis(ehAdmin) {
  return MODULOS.filter((modulo) => ehAdmin || !modulo.somenteAdmin);
}
