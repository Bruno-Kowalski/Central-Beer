import { Link } from "react-router-dom";

export default function AcessoNegado() {
  return (
    <section className="estado-vazio">
      <span className="eyebrow erro">ACESSO RESTRITO</span>
      <h1>Esta área é exclusiva para administradores.</h1>
      <p>Se precisar de acesso, fale com o administrador da loja.</p>
      <Link to="/" className="btn btn-outline-warning btn-sm">
        Voltar para a visão geral
      </Link>
    </section>
  );
}
