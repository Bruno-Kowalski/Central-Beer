import { useCallback, useState } from "react";

import api from "../api/client";
import { errosDeCampo, mensagemDeErro } from "../api/erros";
import { Carregando, ErroCarregamento, Vazio } from "../components/Estado";
import Paginacao from "../components/Paginacao";
import { NOME_FORMA, NOME_STATUS_VENDA } from "../constantes";
import { useApi } from "../hooks/useApi";
import { useAuth } from "../hooks/useAuth";
import { formatarCentavos, formatarDataHora, hojeISO } from "../utils/formatacao";
import { semVazios } from "../utils/parametros";

function SeloStatus({ status }) {
  return (
    <span className={`badge ${status === "CANCELADA" ? "text-bg-danger" : "text-bg-success"}`}>
      {NOME_STATUS_VENDA[status]}
    </span>
  );
}

/** Formas sem repetição, na ordem em que aparecem ("Crédito, PIX"). */
const resumoFormas = (pagamentos) => [...new Set(pagamentos.map((p) => NOME_FORMA[p.forma]))].join(", ");

// --- Cancelamento ------------------------------------------------------------------

function CancelarVenda({ venda, aoCancelar }) {
  const { ehAdmin } = useAuth();
  const [motivo, setMotivo] = useState("");
  const [autorizador, setAutorizador] = useState({ username: "", senha: "" });
  const [confirmando, setConfirmando] = useState(false);
  const [erros, setErros] = useState({});
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);

  function revisar(evento) {
    evento.preventDefault();
    const encontrados = {};
    if (!motivo.trim()) encontrados.motivo = "Informe o motivo do cancelamento.";
    if (!ehAdmin && !autorizador.username.trim()) encontrados.autorizador_username = "Informe o usuário do administrador.";
    if (!ehAdmin && !autorizador.senha) encontrados.autorizador_senha = "Informe a senha do administrador.";
    setErros(encontrados);
    setErro("");
    if (!Object.keys(encontrados).length) setConfirmando(true);
  }

  async function cancelar() {
    setEnviando(true);
    setErro("");
    const corpo = { motivo: motivo.trim() };
    if (!ehAdmin) {
      corpo.autorizador_username = autorizador.username.trim();
      corpo.autorizador_senha = autorizador.senha;
    }
    try {
      const { data } = await api.post(`/vendas/${venda.id}/cancelar/`, corpo);
      setAutorizador({ username: "", senha: "" });
      aoCancelar(data);
    } catch (falha) {
      setErro(mensagemDeErro(falha));
      setErros(errosDeCampo(falha));
      setConfirmando(false);
      // Senha errada não deve ficar no campo para uma nova tentativa às cegas.
      if (falha.response?.status === 403) setAutorizador((atual) => ({ ...atual, senha: "" }));
    } finally {
      setEnviando(false);
    }
  }

  return (
    <form onSubmit={revisar} className="cancelamento" noValidate autoComplete="off">
      <h4 className="subtitulo">Cancelar venda</h4>
      <p className="text-secondary small">
        Cancelamento integral: o estoque de cada item volta e o valor sai do caixa. Só é possível com o caixa da venda
        ainda aberto{ehAdmin ? "" : " e com a autorização de um administrador"}.
      </p>
      <div className="mb-3">
        <label htmlFor="cancelar-motivo" className="form-label">
          Motivo
        </label>
        <input
          id="cancelar-motivo"
          className={`form-control ${erros.motivo ? "is-invalid" : ""}`}
          maxLength={255}
          value={motivo}
          onChange={(e) => {
            setMotivo(e.target.value);
            setConfirmando(false);
          }}
        />
        {erros.motivo && <div className="invalid-feedback">{erros.motivo}</div>}
      </div>
      {!ehAdmin && (
        <div className="campos-lado-a-lado">
          <div className="mb-3">
            <label htmlFor="cancelar-admin" className="form-label">
              Usuário do administrador
            </label>
            <input
              id="cancelar-admin"
              className={`form-control ${erros.autorizador_username ? "is-invalid" : ""}`}
              autoComplete="off"
              value={autorizador.username}
              onChange={(e) => setAutorizador((atual) => ({ ...atual, username: e.target.value }))}
            />
            {erros.autorizador_username && <div className="invalid-feedback">{erros.autorizador_username}</div>}
          </div>
          <div className="mb-3">
            <label htmlFor="cancelar-senha" className="form-label">
              Senha do administrador
            </label>
            <input
              id="cancelar-senha"
              type="password"
              className={`form-control ${erros.autorizador_senha ? "is-invalid" : ""}`}
              autoComplete="new-password"
              value={autorizador.senha}
              onChange={(e) => setAutorizador((atual) => ({ ...atual, senha: e.target.value }))}
            />
            {erros.autorizador_senha && <div className="invalid-feedback">{erros.autorizador_senha}</div>}
          </div>
        </div>
      )}
      {!confirmando ? (
        <button type="submit" className="btn btn-outline-danger">
          Cancelar venda
        </button>
      ) : (
        <div className="alert alert-warning mb-0">
          <p className="mb-2">
            Confirma o cancelamento da venda #{venda.id} ({formatarCentavos(venda.total_centavos)})? Essa ação não pode
            ser desfeita.
          </p>
          <span className="d-flex gap-2">
            <button type="button" className="btn btn-sm btn-outline-light" onClick={() => setConfirmando(false)}>
              Voltar
            </button>
            <button type="button" className="btn btn-sm btn-danger" onClick={cancelar} disabled={enviando}>
              {enviando ? "Cancelando..." : "Confirmar cancelamento"}
            </button>
          </span>
        </div>
      )}
      {erro && <div className="alert alert-danger py-2 mt-3 mb-0">{erro}</div>}
    </form>
  );
}

// --- Detalhe -----------------------------------------------------------------------------

function DetalheVenda({ id, aoFechar, aoAlterar }) {
  const carregar = useCallback((signal) => api.get(`/vendas/${id}/`, { signal }).then((r) => r.data), [id]);
  const { dados: carregada, erro, carregando, recarregar } = useApi(carregar);
  const [atualizada, setAtualizada] = useState(null);
  const venda = atualizada ?? carregada;

  if (!venda && carregando) return <Carregando texto="Carregando a venda..." />;
  if (!venda) return <ErroCarregamento mensagem={erro} aoTentarDeNovo={recarregar} />;

  return (
    <div>
      <div className="cabecalho-pagina">
        <div>
          <span className="eyebrow">VENDA #{venda.id}</span>
          <h3 className="subtitulo mt-1 mb-0">{formatarCentavos(venda.total_centavos)}</h3>
        </div>
        <button type="button" className="btn-close btn-close-white" aria-label="Fechar detalhe" onClick={aoFechar} />
      </div>
      <p className="small text-secondary">
        <SeloStatus status={venda.status} /> {formatarDataHora(venda.realizada_em)} · {venda.atendente.nome} · caixa #
        {venda.caixa}
      </p>

      <ul className="lista-simples">
        {venda.itens.map((item) => (
          <li key={item.id}>
            <div>
              <strong>{item.produto_nome}</strong>
              <span>
                {item.quantidade} {item.modo_venda === "CAIXA" ? `cx (${item.unidades_por_caixa_snapshot} un.)` : "un."} ×{" "}
                {formatarCentavos(item.preco_unitario_centavos_snapshot)}
                {item.modo_venda === "CAIXA" && ` · ${item.quantidade_unidades_baixadas} un.`}
              </span>
            </div>
            <strong>{formatarCentavos(item.subtotal_centavos)}</strong>
          </li>
        ))}
      </ul>

      <h4 className="subtitulo">Pagamentos</h4>
      <ul className="lista-simples">
        {venda.pagamentos.map((p, indice) => (
          <li key={indice}>
            <div>
              <strong>{NOME_FORMA[p.forma]}</strong>
              {p.forma === "DINHEIRO" && p.valor_recebido_centavos !== null && (
                <span>
                  recebido {formatarCentavos(p.valor_recebido_centavos)} · troco {formatarCentavos(p.troco_centavos)}
                </span>
              )}
            </div>
            <strong>{formatarCentavos(p.valor_aplicado_centavos)}</strong>
          </li>
        ))}
      </ul>
      {venda.troco_centavos > 0 && (
        <p className="small mt-2 mb-0">
          Troco total: <strong className="texto-sucesso">{formatarCentavos(venda.troco_centavos)}</strong>
        </p>
      )}

      {venda.status === "CANCELADA" ? (
        <div className="alert alert-danger mt-3 mb-0 small">
          Cancelada em {formatarDataHora(venda.cancelada_em)}
          {venda.autorizador_cancelamento && `, autorizada por ${venda.autorizador_cancelamento.nome}`}.
          <br />
          Motivo: {venda.motivo_cancelamento}
        </div>
      ) : (
        <CancelarVenda
          key={venda.id}
          venda={venda}
          aoCancelar={(cancelada) => {
            setAtualizada(cancelada);
            aoAlterar();
          }}
        />
      )}
    </div>
  );
}

// --- Página --------------------------------------------------------------------------------

export default function Vendas() {
  const [filtros, setFiltros] = useState(() => ({ data_inicio: hojeISO(), data_fim: hojeISO(), status: "" }));
  const [pagina, setPagina] = useState(1);
  const [selecionada, setSelecionada] = useState(null);

  const carregar = useCallback(
    (signal) => api.get("/vendas/", { params: semVazios({ ...filtros, page: pagina }), signal }).then((r) => r.data),
    [filtros, pagina],
  );
  const { dados, erro, carregando, recarregar } = useApi(carregar);

  const filtrar = (campo) => (evento) => {
    setFiltros((atual) => ({ ...atual, [campo]: evento.target.value }));
    setPagina(1);
  };

  return (
    <div className="pagina-grade">
      <section className="painel-cartao area-principal">
        <div className="cabecalho-pagina">
          <div>
            <span className="eyebrow">VENDAS</span>
            <h2>Consulta de vendas</h2>
          </div>
          <button type="button" className="btn btn-outline-secondary btn-sm" onClick={recarregar} disabled={carregando}>
            {carregando ? "Atualizando..." : "Atualizar"}
          </button>
        </div>
        <div className="barra-filtros">
          <div>
            <label htmlFor="vendas-de" className="form-label">
              De
            </label>
            <input id="vendas-de" type="date" className="form-control" value={filtros.data_inicio} onChange={filtrar("data_inicio")} />
          </div>
          <div>
            <label htmlFor="vendas-ate" className="form-label">
              Até
            </label>
            <input id="vendas-ate" type="date" className="form-control" value={filtros.data_fim} onChange={filtrar("data_fim")} />
          </div>
          <div>
            <label htmlFor="vendas-status" className="form-label">
              Situação
            </label>
            <select id="vendas-status" className="form-select" value={filtros.status} onChange={filtrar("status")}>
              <option value="">Todas</option>
              <option value="FINALIZADA">Finalizadas</option>
              <option value="CANCELADA">Canceladas</option>
            </select>
          </div>
        </div>

        {erro && <ErroCarregamento mensagem={erro} aoTentarDeNovo={recarregar} />}
        {!dados && carregando && <Carregando texto="Carregando vendas..." />}
        {dados && dados.results.length === 0 && <Vazio>Nenhuma venda no período.</Vazio>}
        {dados && dados.results.length > 0 && (
          <div className={`table-responsive ${carregando ? "carregando-sobre" : ""}`}>
            <table className="table tabela-escura tabela-clicavel align-middle">
              <thead>
                <tr>
                  <th>#</th>
                  <th>Data</th>
                  <th>Atendente</th>
                  <th>Pagamento</th>
                  <th className="text-end">Total</th>
                  <th>Situação</th>
                </tr>
              </thead>
              <tbody>
                {dados.results.map((v) => (
                  <tr
                    key={v.id}
                    className={selecionada === v.id ? "linha-selecionada" : ""}
                    onClick={() => setSelecionada(v.id)}
                    onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && setSelecionada(v.id)}
                    tabIndex={0}
                    aria-label={`Ver a venda ${v.id}`}
                  >
                    <td>{v.id}</td>
                    <td className="text-nowrap">{formatarDataHora(v.realizada_em)}</td>
                    <td>{v.atendente.nome}</td>
                    <td>{resumoFormas(v.pagamentos)}</td>
                    <td className="text-end text-nowrap">{formatarCentavos(v.total_centavos)}</td>
                    <td>
                      <SeloStatus status={v.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <Paginacao dados={dados} aoMudar={setPagina} desabilitado={carregando} />
      </section>

      <aside className="area-lateral">
        <section className="painel-cartao">
          {selecionada ? (
            <DetalheVenda key={selecionada} id={selecionada} aoFechar={() => setSelecionada(null)} aoAlterar={recarregar} />
          ) : (
            <>
              <h3 className="subtitulo mt-0">Detalhe da venda</h3>
              <p className="text-secondary small mb-0">
                Clique numa venda para ver os itens, os pagamentos e, se preciso, cancelá-la.
              </p>
            </>
          )}
        </section>
      </aside>
    </div>
  );
}
