import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";

import { useAuth } from "../hooks/useAuth";
import { modulosVisiveis } from "../rotas";
import { NOMES_PERFIL } from "../utils/formatacao";

function tituloDaPagina(caminho, modulos) {
  if (caminho === "/") return "Visão geral";
  return modulos.find((m) => caminho.startsWith(m.caminho))?.nome ?? "CentralBeer";
}

export default function Layout() {
  const { usuario, ehAdmin, logout } = useAuth();
  const [menuAberto, setMenuAberto] = useState(false);
  const [saindo, setSaindo] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();
  const modulos = modulosVisiveis(ehAdmin);
  const titulo = tituloDaPagina(location.pathname, modulos);

  useEffect(() => {
    document.title = `${titulo} · CentralBeer`;
  }, [titulo]);

  function fecharMenu() {
    setMenuAberto(false);
  }

  async function aoSair() {
    setSaindo(true);
    await logout();
    navigate("/login", { replace: true });
  }

  return (
    <div className="app-shell">
      <aside className={`sidebar ${menuAberto ? "aberto" : ""}`} aria-label="Menu principal">
        <div className="brand">
          <img src="/logo.png" alt="Logo CentralBeer" />
          <div>
            <strong>CentralBeer</strong>
            <span>GESTÃO DE DISTRIBUIDORA</span>
          </div>
        </div>

        <div className="sidebar-label">MENU PRINCIPAL</div>
        <nav className="navigation">
          <NavLink to="/" end className="nav-item" onClick={fecharMenu}>
            <span className="nav-code">00</span>
            Visão geral
          </NavLink>
          {modulos.map((modulo) => (
            <NavLink key={modulo.caminho} to={modulo.caminho} className="nav-item" onClick={fecharMenu}>
              <span className="nav-code">{modulo.codigo}</span>
              {modulo.nome}
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-footer">
          <span className="status-dot" />
          {import.meta.env.DEV ? "Ambiente de desenvolvimento" : "Conectado"}
        </div>
      </aside>

      {menuAberto && <div className="sidebar-fundo" onClick={fecharMenu} aria-hidden="true" />}

      <div className="main-area">
        <header className="topbar">
          <div className="topbar-titulo">
            <button
              type="button"
              className="botao-menu"
              onClick={() => setMenuAberto((aberto) => !aberto)}
              aria-label={menuAberto ? "Fechar menu" : "Abrir menu"}
              aria-expanded={menuAberto}
            >
              <span />
              <span />
              <span />
            </button>
            <div>
              <span className="topbar-label">CENTRALBEER / {titulo.toUpperCase()}</span>
              <p>{titulo}</p>
            </div>
          </div>

          <div className="topbar-usuario">
            <div className="usuario-identificacao">
              <strong>{usuario.nome}</strong>
              <span className={`perfil-tag ${ehAdmin ? "admin" : ""}`}>{NOMES_PERFIL[usuario.perfil]}</span>
            </div>
            <button type="button" className="btn btn-outline-secondary btn-sm" onClick={aoSair} disabled={saindo}>
              {saindo ? "Saindo..." : "Sair"}
            </button>
          </div>
        </header>

        <main className="content">
          <Outlet />
          <footer className="main-footer">CentralBeer © 2026 · Gestão de estoque, vendas e caixa.</footer>
        </main>
      </div>
    </div>
  );
}
