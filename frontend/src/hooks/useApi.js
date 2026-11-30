import { useCallback, useEffect, useState } from "react";

import { mensagemDeErro } from "../api/erros";

/**
 * Carrega dados da API e expõe { dados, erro, carregando, recarregar }.
 *
 * `carregar(signal)` é uma função async ESTÁVEL (definida fora do componente ou
 * com useCallback): quando ela muda (ex.: filtros), os dados são recarregados.
 * O `signal` cancela a requisição anterior ao trocar de filtro ou sair da tela.
 */
export function useApi(carregar) {
  const [estado, setEstado] = useState({ dados: null, erro: "", carregando: true });
  const [versao, setVersao] = useState(0);

  useEffect(() => {
    const controle = new AbortController();
    carregar(controle.signal)
      .then((dados) => {
        if (!controle.signal.aborted) setEstado({ dados, erro: "", carregando: false });
      })
      .catch((erro) => {
        if (!controle.signal.aborted) {
          setEstado((anterior) => ({ ...anterior, erro: mensagemDeErro(erro), carregando: false }));
        }
      });
    return () => controle.abort();
  }, [carregar, versao]);

  const recarregar = useCallback(() => {
    setEstado((anterior) => ({ ...anterior, carregando: true }));
    setVersao((v) => v + 1);
  }, []);

  return { ...estado, recarregar };
}
