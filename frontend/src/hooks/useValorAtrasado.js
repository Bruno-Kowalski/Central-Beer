import { useEffect, useState } from "react";

/** Devolve `valor` só depois de `ms` sem mudanças (busca enquanto digita, sem 1 requisição por tecla). */
export function useValorAtrasado(valor, ms = 300) {
  const [atrasado, setAtrasado] = useState(valor);

  useEffect(() => {
    const temporizador = setTimeout(() => setAtrasado(valor), ms);
    return () => clearTimeout(temporizador);
  }, [valor, ms]);

  return atrasado;
}
