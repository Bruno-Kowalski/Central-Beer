/**
 * Formatação de valores para exibição. Dinheiro é sempre tratado em centavos
 * inteiros (como a API); nada de float acumulado.
 */

/** 4750 → "R$ 47,50"; -100 → "-R$ 1,00". */
export function formatarCentavos(centavos) {
  if (centavos === null || centavos === undefined || Number.isNaN(Number(centavos))) return "—";
  const valor = Math.trunc(Number(centavos));
  const sinal = valor < 0 ? "-" : "";
  const absoluto = Math.abs(valor);
  const reais = Math.floor(absoluto / 100).toLocaleString("pt-BR");
  const resto = String(absoluto % 100).padStart(2, "0");
  return `${sinal}R$ ${reais},${resto}`;
}

/**
 * Texto digitado → centavos. Aceita "47,50", "47.50", "1.234,56", "R$ 10", "10".
 * Devolve null se o texto não for um valor válido.
 */
export function paraCentavos(texto) {
  if (texto === null || texto === undefined) return null;
  let limpo = String(texto).replace(/R\$|\s/g, "");
  if (!limpo) return null;
  const negativo = limpo.startsWith("-");
  limpo = limpo.replace(/^-/, "");

  // A última vírgula ou ponto seguido de 1 ou 2 dígitos é o separador decimal.
  const decimal = limpo.match(/[.,](\d{1,2})$/);
  let inteiros = decimal ? limpo.slice(0, decimal.index) : limpo;
  const fracao = decimal ? decimal[1].padEnd(2, "0") : "00";
  inteiros = inteiros.replace(/[.,]/g, ""); // separadores de milhar
  if (!/^\d+$/.test(inteiros || "0")) return null;

  const centavos = Number(inteiros || "0") * 100 + Number(fracao);
  return negativo ? -centavos : centavos;
}

const FORMATO_DATA_HORA = new Intl.DateTimeFormat("pt-BR", {
  timeZone: "America/Sao_Paulo",
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});

const FORMATO_DATA = new Intl.DateTimeFormat("pt-BR", {
  timeZone: "America/Sao_Paulo",
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
});

/** "2026-11-29T14:30:00-03:00" → "29/11/2026 14:30" (horário de Brasília). */
export function formatarDataHora(iso) {
  if (!iso) return "—";
  const data = new Date(iso);
  return Number.isNaN(data.getTime()) ? "—" : FORMATO_DATA_HORA.format(data).replace(",", "");
}

/** "2026-11-29" → "29/11/2026" (datas sem hora não sofrem conversão de fuso). */
export function formatarData(valor) {
  if (!valor) return "—";
  if (/^\d{4}-\d{2}-\d{2}$/.test(valor)) {
    const [ano, mes, dia] = valor.split("-");
    return `${dia}/${mes}/${ano}`;
  }
  const data = new Date(valor);
  return Number.isNaN(data.getTime()) ? "—" : FORMATO_DATA.format(data);
}

export const NOMES_PERFIL = { ADMINISTRADOR: "Administrador", ATENDENTE: "Atendente" };

/** Data de hoje no fuso de Brasília, no formato da API ("2026-11-29"). */
export function hojeISO() {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "America/Sao_Paulo" }).format(new Date());
}

/** Centavos → texto editável sem "R$" (4750 → "47,50"); vazio para null. */
export function centavosParaTexto(centavos) {
  if (centavos === null || centavos === undefined) return "";
  return formatarCentavos(centavos).replace(/^-?R\$\s/, (m) => (m.startsWith("-") ? "-" : ""));
}
