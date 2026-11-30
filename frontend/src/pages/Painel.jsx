import { Link } from "react-router-dom";

import { useAuth } from "../hooks/useAuth";
import { modulosVisiveis } from "../rotas";

export default function Painel() {
  const { usuario, ehAdmin } = useAuth();
  const primeiroNome = usuario.nome.split(" ")[0];

  return (
    <>
      <section className="welcome-section">
        <div>
          <span className="eyebrow">VISÃO GERAL</span>
          <h1>Olá, {primeiroNome}.</h1>
          <p>Centralize a gestão de produtos, estoque, vendas e caixa em um único lugar.</p>
        </div>
        <div className="welcome-symbol">CB</div>
      </section>

      <section className="section-block">
        <div className="section-heading">
          <h2>Módulos do sistema</h2>
          <p>Acesse as áreas disponíveis para o seu perfil.</p>
        </div>
        <div className="module-grid">
          {modulosVisiveis(ehAdmin).map((modulo) => (
            <Link to={modulo.caminho} className="module-card" key={modulo.caminho}>
              <div className="module-card-header">
                <span className="module-code">{modulo.codigo}</span>
                {modulo.somenteAdmin && <span className="planned-tag">ADMINISTRADOR</span>}
              </div>
              <h3>{modulo.nome}</h3>
              <p>{modulo.descricao}</p>
            </Link>
          ))}
        </div>
      </section>
    </>
  );
}
