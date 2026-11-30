/** Navegação "anterior / próxima" para as listas paginadas da API ({count, page, page_size}). */
export default function Paginacao({ dados, aoMudar, desabilitado }) {
  if (!dados || !dados.count) return null;
  const totalPaginas = Math.max(1, Math.ceil(dados.count / dados.page_size));
  const inicio = (dados.page - 1) * dados.page_size + 1;
  const fim = Math.min(dados.page * dados.page_size, dados.count);

  return (
    <nav className="paginacao" aria-label="Paginação">
      <small>
        {inicio}–{fim} de {dados.count}
      </small>
      {totalPaginas > 1 && (
        <span className="d-flex align-items-center gap-2">
          <button
            type="button"
            className="btn btn-sm btn-outline-secondary"
            disabled={desabilitado || !dados.previous}
            onClick={() => aoMudar(dados.page - 1)}
          >
            Anterior
          </button>
          <small>
            Página {dados.page} de {totalPaginas}
          </small>
          <button
            type="button"
            className="btn btn-sm btn-outline-secondary"
            disabled={desabilitado || !dados.next}
            onClick={() => aoMudar(dados.page + 1)}
          >
            Próxima
          </button>
        </span>
      )}
    </nav>
  );
}
