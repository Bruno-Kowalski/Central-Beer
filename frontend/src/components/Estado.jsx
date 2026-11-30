/** Blocos de estado reutilizáveis: carregando, erro com "tentar de novo" e vazio. */

export function Carregando({ texto = "Carregando..." }) {
  return (
    <div className="estado-inline" role="status">
      <span className="spinner-border spinner-border-sm text-warning me-2" aria-hidden="true" />
      {texto}
    </div>
  );
}

export function ErroCarregamento({ mensagem, aoTentarDeNovo }) {
  return (
    <div className="alert alert-danger d-flex flex-wrap align-items-center justify-content-between gap-2" role="alert">
      <span>{mensagem}</span>
      {aoTentarDeNovo && (
        <button type="button" className="btn btn-sm btn-outline-light" onClick={aoTentarDeNovo}>
          Tentar de novo
        </button>
      )}
    </div>
  );
}

export function Vazio({ children }) {
  return <p className="estado-inline text-secondary">{children}</p>;
}
