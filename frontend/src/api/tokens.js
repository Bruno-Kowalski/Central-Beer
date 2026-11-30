/**
 * Armazenamento dos tokens JWT.
 *
 * - access: só em memória (some ao recarregar a página; é renovado pelo refresh).
 * - refresh: localStorage, para manter a sessão entre recarregamentos.
 *   Decisão acadêmica: um cookie httpOnly seria mais seguro contra XSS
 *   (trade-off registrado no README).
 */

const CHAVE_REFRESH = "centralbeer.refresh";

let accessToken = null;

export function obterAccess() {
  return accessToken;
}

export function obterRefresh() {
  try {
    return window.localStorage.getItem(CHAVE_REFRESH);
  } catch {
    return null;
  }
}

export function salvarTokens({ access, refresh }) {
  if (access) accessToken = access;
  if (refresh) {
    try {
      window.localStorage.setItem(CHAVE_REFRESH, refresh);
    } catch {
      // Navegação privada sem localStorage: a sessão dura só enquanto a aba estiver aberta.
    }
  }
}

export function limparTokens() {
  accessToken = null;
  try {
    window.localStorage.removeItem(CHAVE_REFRESH);
  } catch {
    // ignore
  }
}

export { CHAVE_REFRESH };
