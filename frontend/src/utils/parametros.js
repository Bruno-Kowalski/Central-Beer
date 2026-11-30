/**
 * Remove filtros vazios antes de enviar à API. Um select "Todos" (valor "")
 * não pode virar `?ativo=` — o servidor trataria como filtro inválido.
 */
export function semVazios(filtros) {
  return Object.fromEntries(
    Object.entries(filtros).filter(([, valor]) => valor !== "" && valor !== null && valor !== undefined),
  );
}

/** Texto de um campo numérico → inteiro ≥ mínimo, ou null se inválido ("" também é null). */
export function inteiroOuNulo(texto, minimo = 0) {
  const limpo = String(texto ?? "").trim();
  if (!/^\d+$/.test(limpo)) return null;
  const numero = Number(limpo);
  return numero >= minimo ? numero : null;
}
