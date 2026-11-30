import axios from "axios";

import { BACKEND_URL, TIMEOUT_MS } from "../config";
import api from "./client";
import { limparTokens, obterRefresh, salvarTokens } from "./tokens";

export async function entrar(username, password) {
  const { data } = await api.post("/auth/login/", { username, password });
  salvarTokens(data);
  return data.usuario;
}

export async function buscarUsuarioLogado() {
  const { data } = await api.get("/auth/me/");
  return data;
}

/** Revoga o refresh no servidor (melhor esforço) e limpa os tokens locais. */
export async function sair() {
  const refresh = obterRefresh();
  limparTokens();
  if (refresh) {
    try {
      await api.post("/auth/logout/", { refresh });
    } catch {
      // Já saímos localmente; se o servidor estiver fora, o refresh expira sozinho.
    }
  }
}

/** Acorda o backend (cold start do Render) e informa se ele respondeu. */
export async function verificarServidor() {
  try {
    await axios.get(`${BACKEND_URL}/health/`, { timeout: TIMEOUT_MS });
    return true;
  } catch {
    return false;
  }
}
