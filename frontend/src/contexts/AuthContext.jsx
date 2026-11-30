import { useCallback, useEffect, useMemo, useState } from "react";

import { buscarUsuarioLogado, entrar, sair } from "../api/auth";
import { definirAoExpirarSessao, renovarAccess } from "../api/client";
import { CHAVE_REFRESH, limparTokens, obterRefresh } from "../api/tokens";
import { AuthContext } from "./auth-context";

export const PERFIL_ADMINISTRADOR = "ADMINISTRADOR";

export function AuthProvider({ children }) {
  const [usuario, setUsuario] = useState(null);
  // Só "carrega" se houver uma sessão salva para restaurar.
  const [carregando, setCarregando] = useState(() => Boolean(obterRefresh()));
  const [sessaoExpirada, setSessaoExpirada] = useState(false);

  // Ao abrir/recarregar a página: troca o refresh salvo por um access novo e busca o usuário.
  useEffect(() => {
    if (!obterRefresh()) return undefined;
    let ativo = true;
    (async () => {
      try {
        await renovarAccess();
        const dados = await buscarUsuarioLogado();
        if (ativo) setUsuario(dados);
      } catch {
        limparTokens();
        if (ativo) setSessaoExpirada(true);
      } finally {
        if (ativo) setCarregando(false);
      }
    })();
    return () => {
      ativo = false;
    };
  }, []);

  // O cliente HTTP avisa quando não consegue mais renovar a sessão.
  useEffect(() => {
    definirAoExpirarSessao(() => {
      setUsuario(null);
      setSessaoExpirada(true);
    });
    return () => definirAoExpirarSessao(() => {});
  }, []);

  // Logout em outra aba encerra a sessão nesta também.
  useEffect(() => {
    function aoMudarStorage(evento) {
      if (evento.key === CHAVE_REFRESH && !evento.newValue) setUsuario(null);
    }
    window.addEventListener("storage", aoMudarStorage);
    return () => window.removeEventListener("storage", aoMudarStorage);
  }, []);

  const login = useCallback(async (username, password) => {
    const dados = await entrar(username, password);
    setSessaoExpirada(false);
    setUsuario(dados);
    return dados;
  }, []);

  const logout = useCallback(async () => {
    setUsuario(null);
    setSessaoExpirada(false);
    await sair();
  }, []);

  const valor = useMemo(
    () => ({
      usuario,
      carregando,
      sessaoExpirada,
      ehAdmin: usuario?.perfil === PERFIL_ADMINISTRADOR,
      login,
      logout,
    }),
    [usuario, carregando, sessaoExpirada, login, logout],
  );

  return <AuthContext.Provider value={valor}>{children}</AuthContext.Provider>;
}
