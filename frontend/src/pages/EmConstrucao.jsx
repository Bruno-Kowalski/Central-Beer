import { Link } from "react-router-dom";

/** Telas dos módulos que chegam na etapa 9. */
export default function EmConstrucao({ titulo }) {
  return (
    <section className="estado-vazio">
      <span className="eyebrow">EM DESENVOLVIMENTO</span>
      <h1>{titulo}</h1>
      <p>Esta tela está sendo construída e chega na próxima etapa do projeto.</p>
      <Link to="/" className="btn btn-outline-warning btn-sm">
        Voltar para a visão geral
      </Link>
    </section>
  );
}
