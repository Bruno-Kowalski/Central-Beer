import { useEffect, useState } from "react";

import { AVISO_LENTIDAO_MS } from "../config";

/** Carregamento em tela cheia; avisa quando o servidor está demorando (cold start). */
export default function TelaCarregando({ mensagem = "Carregando..." }) {
  const [demorando, setDemorando] = useState(false);

  useEffect(() => {
    const temporizador = setTimeout(() => setDemorando(true), AVISO_LENTIDAO_MS);
    return () => clearTimeout(temporizador);
  }, []);

  return (
    <div className="tela-carregando" role="status" aria-live="polite">
      <img src="/logo.png" alt="" className="tela-carregando-logo" />
      <div className="spinner-border text-warning" aria-hidden="true" />
      <p>{mensagem}</p>
      {demorando && (
        <p className="aviso-lentidao">
          Conectando ao servidor... no primeiro acesso do dia isso pode levar até um minuto.
        </p>
      )}
    </div>
  );
}
