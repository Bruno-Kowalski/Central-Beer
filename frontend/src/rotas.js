/**
 * Módulos do menu. `somenteAdmin` esconde o item para atendentes — mas a
 * permissão de verdade é sempre validada no servidor.
 */
export const MODULOS = [
  { caminho: "/pdv", nome: "PDV", codigo: "01", descricao: "Registrar vendas com pagamento dividido e troco." },
  { caminho: "/produtos", nome: "Produtos", codigo: "02", descricao: "Cadastro, consulta e preços dos produtos." },
  { caminho: "/estoque", nome: "Estoque", codigo: "03", descricao: "Saldos, entradas, ajustes e histórico." },
  { caminho: "/caixa", nome: "Caixa", codigo: "04", descricao: "Abertura, sangria, reforço e fechamento." },
  { caminho: "/vendas", nome: "Vendas", codigo: "05", descricao: "Consulta de vendas e cancelamentos." },
  {
    caminho: "/notas-fiscais",
    nome: "Notas fiscais",
    codigo: "06",
    descricao: "NFC-e enviadas, pendentes e canceladas, com reenvio à SEFAZ.",
  },
  {
    caminho: "/relatorios",
    nome: "Relatórios",
    codigo: "07",
    descricao: "Estoque, vendas e fechamento, com exportação CSV.",
    somenteAdmin: true,
  },
  {
    caminho: "/usuarios",
    nome: "Usuários",
    codigo: "08",
    descricao: "Contas de acesso e perfis.",
    somenteAdmin: true,
  },
];

export function modulosVisiveis(ehAdmin) {
  return MODULOS.filter((modulo) => ehAdmin || !modulo.somenteAdmin);
}
