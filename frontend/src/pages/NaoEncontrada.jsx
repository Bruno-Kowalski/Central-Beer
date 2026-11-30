import { Link } from "react-router-dom";

export default function NaoEncontrada() {
  return (
    <section className="estado-vazio">
      <span className="eyebrow">ERRO 404</span>
      <h1>Página não encontrada.</h1>
      <p>O endereço acessado não existe no CentralBeer.</p>
      <Link to="/" className="btn btn-outline-warning btn-sm">
        Voltar para a visão geral
      </Link>
    </section>
  );
}
