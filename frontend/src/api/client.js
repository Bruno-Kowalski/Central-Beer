import axios from "axios";

import { API_URL, TIMEOUT_MS } from "../config";
import { limparTokens, obterAccess, obterRefresh, salvarTokens } from "./tokens";

/** Cliente HTTP da API. Todas as telas usam esta instância. */
const api = axios.create({
  baseURL: API_URL,
  timeout: TIMEOUT_MS,
  headers: { "Content-Type": "application/json" },
});

/** Rotas de autenticação nunca disparam a renovação automática. */
const ROTAS_SEM_RENOVACAO = ["/auth/login/", "/auth/refresh/", "/auth/logout/"];

let aoExpirarSessao = () => {};

/** O AuthContext registra aqui o que fazer quando a sessão não puder ser renovada. */
export function definirAoExpirarSessao(callback) {
  aoExpirarSessao = callback;
}

// --- Renovação do access token ------------------------------------------------
// Várias requisições podem receber 401 ao mesmo tempo (ex.: o painel carrega 4
// indicadores). Todas aguardam a MESMA renovação, que acontece uma única vez.
let renovacaoEmAndamento = null;

async function chamarRefresh(refresh) {
  const { data } = await axios.post(`${API_URL}/auth/refresh/`, { refresh }, { timeout: TIMEOUT_MS });
  salvarTokens(data); // a rotação devolve um refresh novo; o antigo é revogado no servidor
  return data.access;
}

/**
 * Renova o access token usando o refresh salvo.
 * Se outra aba já tiver renovado (e revogado o refresh que tínhamos), tenta de
 * novo com o refresh mais recente gravado no localStorage.
 */
export function renovarAccess() {
  if (!renovacaoEmAndamento) {
    renovacaoEmAndamento = (async () => {
      const refreshUsado = obterRefresh();
      if (!refreshUsado) throw new Error("sem_refresh");
      try {
        return await chamarRefresh(refreshUsado);
      } catch (erro) {
        const refreshAtual = obterRefresh();
        if (erro.response?.status === 401 && refreshAtual && refreshAtual !== refreshUsado) {
          return chamarRefresh(refreshAtual);
        }
        throw erro;
      }
    })().finally(() => {
      renovacaoEmAndamento = null;
    });
  }
  return renovacaoEmAndamento;
}

// --- Interceptors -------------------------------------------------------------

api.interceptors.request.use((config) => {
  const access = obterAccess();
  if (access) config.headers.Authorization = `Bearer ${access}`;
  return config;
});

api.interceptors.response.use(
  (resposta) => resposta,
  async (erro) => {
    const original = erro.config;
    const rotaDeAuth = ROTAS_SEM_RENOVACAO.some((rota) => original?.url?.includes(rota));

    if (erro.response?.status !== 401 || !original || original._repetida || rotaDeAuth) {
      throw erro;
    }

    original._repetida = true; // repete no máximo uma vez
    try {
      const access = await renovarAccess();
      original.headers.Authorization = `Bearer ${access}`;
      return api(original);
    } catch {
      limparTokens();
      aoExpirarSessao();
      throw erro;
    }
  },
);

export default api;
