import { useEffect, useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";

import { verificarServidor } from "../api/auth";
import { mensagemDeErro } from "../api/erros";
import { AVISO_LENTIDAO_MS } from "../config";
import { useAuth } from "../hooks/useAuth";

const STATUS_SERVIDOR = {
  verificando: { texto: "Conectando ao servidor...", classe: "verificando" },
  online: { texto: "Servidor disponível", classe: "online" },
  offline: { texto: "Servidor indisponível no momento", classe: "offline" },
};

export default function Login() {
  const { usuario, login, sessaoExpirada } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const destino = location.state?.de?.pathname || "/";

  const [username, setUsername] = useState("");
  const [senha, setSenha] = useState("");
  const [mostrarSenha, setMostrarSenha] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [demorando, setDemorando] = useState(false);
  const [erro, setErro] = useState("");
  const [servidor, setServidor] = useState("verificando");

  useEffect(() => {
    document.title = "Entrar · CentralBeer";
  }, []);

  // Já "acorda" o backend enquanto o usuário digita (cold start do Render).
  useEffect(() => {
    let ativo = true;
    verificarServidor().then((ok) => ativo && setServidor(ok ? "online" : "offline"));
    return () => {
      ativo = false;
    };
  }, []);

  if (usuario) return <Navigate to={destino} replace />;

  async function aoEnviar(evento) {
    evento.preventDefault();
    if (!username.trim() || !senha) {
      setErro("Informe usuário e senha.");
      return;
    }
    setErro("");
    setEnviando(true);
    const temporizador = setTimeout(() => setDemorando(true), AVISO_LENTIDAO_MS);
    try {
      await login(username.trim(), senha);
      navigate(destino, { replace: true });
    } catch (falha) {
      setErro(
        falha.response?.status === 401
          ? "Usuário ou senha inválidos, ou usuário inativo."
          : mensagemDeErro(falha, "Não foi possível entrar."),
      );
      setSenha("");
    } finally {
      clearTimeout(temporizador);
      setDemorando(false);
      setEnviando(false);
    }
  }

  const status = STATUS_SERVIDOR[servidor];

  return (
    <div className="login-pagina">
      <main className="login-cartao">
        <div className="login-marca">
          <img src="/logo.png" alt="Logo CentralBeer" />
          <div>
            <strong>CentralBeer</strong>
            <span>GESTÃO DE DISTRIBUIDORA</span>
          </div>
        </div>

        <h1>Entrar</h1>
        <p className="login-subtitulo">Acesse com seu usuário e senha.</p>

        {sessaoExpirada && !erro && (
          <div className="alert alert-warning py-2" role="status">
            Sua sessão expirou. Entre novamente.
          </div>
        )}
        {erro && (
          <div className="alert alert-danger py-2" role="alert">
            {erro}
          </div>
        )}

        <form onSubmit={aoEnviar} noValidate>
          <div className="mb-3">
            <label htmlFor="username" className="form-label">
              Usuário
            </label>
            <input
              id="username"
              className="form-control"
              autoComplete="username"
              autoCapitalize="none"
              spellCheck={false}
              autoFocus
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              disabled={enviando}
            />
          </div>

          <div className="mb-4">
            <label htmlFor="senha" className="form-label">
              Senha
            </label>
            <div className="input-group">
              <input
                id="senha"
                type={mostrarSenha ? "text" : "password"}
                className="form-control"
                autoComplete="current-password"
                value={senha}
                onChange={(e) => setSenha(e.target.value)}
                disabled={enviando}
              />
              <button
                type="button"
                className="btn btn-outline-secondary"
                onClick={() => setMostrarSenha((v) => !v)}
                aria-label={mostrarSenha ? "Ocultar senha" : "Mostrar senha"}
              >
                {mostrarSenha ? "Ocultar" : "Mostrar"}
              </button>
            </div>
          </div>

          <button type="submit" className="btn btn-primary w-100 py-2" disabled={enviando}>
            {enviando && <span className="spinner-border spinner-border-sm me-2" aria-hidden="true" />}
            {enviando ? "Entrando..." : "Entrar"}
          </button>

          {demorando && (
            <p className="aviso-lentidao mt-3" role="status">
              Conectando ao servidor... no primeiro acesso do dia isso pode levar até um minuto.
            </p>
          )}
        </form>

        <div className={`login-servidor ${status.classe}`} role="status" aria-live="polite">
          <span className="status-dot" />
          {status.texto}
        </div>
      </main>
    </div>
  );
}
