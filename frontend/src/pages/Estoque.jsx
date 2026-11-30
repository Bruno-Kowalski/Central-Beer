import { useCallback, useState } from "react";

import api from "../api/client";
import { errosDeCampo, mensagemDeErro } from "../api/erros";
import { Carregando, ErroCarregamento, Vazio } from "../components/Estado";
import Paginacao from "../components/Paginacao";
import { NOME_TIPO_ESTOQUE, OPCOES_ATIVO, TIPOS_ESTOQUE_POSITIVOS } from "../constantes";
import { useApi } from "../hooks/useApi";
import { useAuth } from "../hooks/useAuth";
import { useValorAtrasado } from "../hooks/useValorAtrasado";
import { formatarDataHora } from "../utils/formatacao";
import { inteiroOuNulo, semVazios } from "../utils/parametros";

const OPERACOES = [
  { valor: "ENTRADA", nome: "Entrada" },
  { valor: "AJUSTE_POSITIVO", nome: "Ajuste +" },
  { valor: "AJUSTE_NEGATIVO", nome: "Ajuste −" },
];

/** "26 un." ou "26 un. (2 cx + 2)" quando o produto é vendido em caixas. */
function descreverSaldo(unidades, porCaixa) {
  if (porCaixa <= 1 || unidades < porCaixa) return `${unidades} un.`;
  const caixas = Math.floor(unidades / porCaixa);
  const resto = unidades % porCaixa;
  return `${unidades} un. (${caixas} cx${resto ? ` + ${resto}` : ""})`;
}

// --- Entrada / ajuste (admin) ----------------------------------------------------

function Movimentar({ produto, aoRegistrar, aoCancelar }) {
  const [operacao, setOperacao] = useState("ENTRADA");
  const [modo, setModo] = useState("UNIDADE");
  const [quantidade, setQuantidade] = useState("");
  const [motivo, setMotivo] = useState("");
  const [erros, setErros] = useState({});
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);

  const ehEntrada = operacao === "ENTRADA";
  const porCaixa = ehEntrada && modo === "CAIXA";
  const numero = inteiroOuNulo(quantidade, 1);
  const unidades = numero === null ? null : numero * (porCaixa ? produto.unidades_por_caixa : 1);
  const novoSaldo =
    unidades === null
      ? null
      : produto.estoque_atual_unidades + (operacao === "AJUSTE_NEGATIVO" ? -unidades : unidades);

  async function registrar(evento) {
    evento.preventDefault();
    const encontrados = {};
    if (numero === null) encontrados.quantidade = "Informe uma quantidade inteira maior que zero.";
    if (!ehEntrada && !motivo.trim()) encontrados.motivo = "O motivo é obrigatório em ajustes.";
    if (novoSaldo !== null && novoSaldo < 0) encontrados.quantidade = "O ajuste deixaria o estoque negativo.";
    setErros(encontrados);
    setErro("");
    if (Object.keys(encontrados).length) return;

    setEnviando(true);
    try {
      if (ehEntrada) {
        await api.post("/estoque/entradas/", { produto_id: produto.produto_id, modo, quantidade: numero, motivo: motivo.trim() });
      } else {
        await api.post("/estoque/ajustes/", {
          produto_id: produto.produto_id,
          tipo: operacao,
          quantidade_unidades: numero,
          motivo: motivo.trim(),
        });
      }
      aoRegistrar(`${NOME_TIPO_ESTOQUE[operacao]} de ${unidades} un. registrada em ${produto.nome}.`);
    } catch (falha) {
      setErro(mensagemDeErro(falha));
      const porCampo = errosDeCampo(falha);
      setErros({ quantidade: porCampo.quantidade || porCampo.quantidade_unidades, motivo: porCampo.motivo });
    } finally {
      setEnviando(false);
    }
  }

  return (
    <form onSubmit={registrar} noValidate>
      <h3 className="subtitulo mt-0">Movimentar estoque</h3>
      <p className="mb-3">
        <strong>{produto.nome}</strong>
        <small className="d-block text-secondary">
          {produto.codigo_interno} · saldo atual {descreverSaldo(produto.estoque_atual_unidades, produto.unidades_por_caixa)}
        </small>
      </p>

      <div className="btn-group w-100 mb-3" role="group" aria-label="Operação">
        {OPERACOES.map((o) => (
          <button
            key={o.valor}
            type="button"
            className={`btn ${operacao === o.valor ? "btn-primary" : "btn-outline-secondary"}`}
            aria-pressed={operacao === o.valor}
            onClick={() => setOperacao(o.valor)}
          >
            {o.nome}
          </button>
        ))}
      </div>

      {ehEntrada && produto.unidades_por_caixa > 1 && (
        <div className="btn-group btn-group-sm mb-3" role="group" aria-label="Quantidade em">
          {[
            ["UNIDADE", "Unidades"],
            ["CAIXA", `Caixas (${produto.unidades_por_caixa} un.)`],
          ].map(([valor, nome]) => (
            <button
              key={valor}
              type="button"
              className={`btn ${modo === valor ? "btn-outline-warning active" : "btn-outline-secondary"}`}
              aria-pressed={modo === valor}
              onClick={() => setModo(valor)}
            >
              {nome}
            </button>
          ))}
        </div>
      )}

      <div className="mb-3">
        <label htmlFor="mov-quantidade" className="form-label">
          Quantidade {porCaixa ? "(caixas)" : "(unidades)"}
        </label>
        <input
          id="mov-quantidade"
          className={`form-control ${erros.quantidade ? "is-invalid" : ""}`}
          inputMode="numeric"
          autoComplete="off"
          value={quantidade}
          onChange={(e) => setQuantidade(e.target.value)}
          autoFocus
        />
        {erros.quantidade && <div className="invalid-feedback">{erros.quantidade}</div>}
        {novoSaldo !== null && novoSaldo >= 0 && (
          <div className="form-text">
            {porCaixa && `${unidades} unidades · `}saldo depois: {descreverSaldo(novoSaldo, produto.unidades_por_caixa)}
          </div>
        )}
      </div>
      <div className="mb-3">
        <label htmlFor="mov-motivo-estoque" className="form-label">
          Motivo {ehEntrada ? "(opcional)" : ""}
        </label>
        <input
          id="mov-motivo-estoque"
          className={`form-control ${erros.motivo ? "is-invalid" : ""}`}
          maxLength={255}
          placeholder={ehEntrada ? "Ex.: NF 1234" : "Ex.: garrafas quebradas"}
          value={motivo}
          onChange={(e) => setMotivo(e.target.value)}
        />
        {erros.motivo && <div className="invalid-feedback">{erros.motivo}</div>}
      </div>
      <div className="d-flex gap-2">
        <button type="submit" className="btn btn-primary" disabled={enviando}>
          {enviando ? "Registrando..." : "Registrar"}
        </button>
        <button type="button" className="btn btn-outline-secondary" onClick={aoCancelar} disabled={enviando}>
          Cancelar
        </button>
      </div>
      {erro && <div className="alert alert-danger py-2 mt-3 mb-0">{erro}</div>}
    </form>
  );
}

// --- Histórico de movimentações (admin) --------------------------------------------------

function Historico({ produto, aoLimparProduto, versao }) {
  const [filtros, setFiltros] = useState({ tipo: "", data_inicio: "", data_fim: "" });
  const produtoId = produto?.produto_id ?? "";
  // A página volta para 1 quando o produto selecionado muda (estado derivado, sem efeito).
  const [paginacao, setPaginacao] = useState({ produtoId, pagina: 1 });
  const pagina = paginacao.produtoId === produtoId ? paginacao.pagina : 1;
  const setPagina = (nova) => setPaginacao({ produtoId, pagina: nova });

  // `versao` muda a cada entrada/ajuste registrado: recria a função e recarrega o histórico.
  const carregar = useCallback(
    (signal) =>
      api
        .get("/movimentacoes/", { params: semVazios({ ...filtros, produto: produtoId, page: pagina }), signal })
        .then((r) => r.data),
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `versao` é o gatilho intencional de recarga
    [filtros, produtoId, pagina, versao],
  );
  const { dados, erro, carregando, recarregar } = useApi(carregar);

  const filtrar = (campo) => (evento) => {
    setFiltros((atual) => ({ ...atual, [campo]: evento.target.value }));
    setPagina(1);
  };

  return (
    <section className="painel-cartao">
      <div className="cabecalho-pagina">
        <h3 className="subtitulo m-0">Histórico de movimentações</h3>
        {produto && (
          <span className="badge text-bg-dark border border-secondary d-inline-flex align-items-center gap-2">
            {produto.nome}
            <button type="button" className="btn-close btn-close-white" aria-label="Ver todos os produtos" onClick={aoLimparProduto} />
          </span>
        )}
      </div>
      <div className="barra-filtros">
        <select className="form-select" aria-label="Tipo" value={filtros.tipo} onChange={filtrar("tipo")}>
          <option value="">Todos os tipos</option>
          {Object.entries(NOME_TIPO_ESTOQUE).map(([valor, nome]) => (
            <option key={valor} value={valor}>
              {nome}
            </option>
          ))}
        </select>
        <input type="date" className="form-control" aria-label="De" value={filtros.data_inicio} onChange={filtrar("data_inicio")} />
        <input type="date" className="form-control" aria-label="Até" value={filtros.data_fim} onChange={filtrar("data_fim")} />
      </div>
      {erro && <ErroCarregamento mensagem={erro} aoTentarDeNovo={recarregar} />}
      {!dados && carregando && <Carregando />}
      {dados && dados.results.length === 0 && <Vazio>Nenhuma movimentação encontrada.</Vazio>}
      {dados && dados.results.length > 0 && (
        <div className={`table-responsive ${carregando ? "carregando-sobre" : ""}`}>
          <table className="table tabela-escura align-middle">
            <thead>
              <tr>
                <th>Data</th>
                <th>Produto</th>
                <th>Tipo</th>
                <th className="text-end">Qtd.</th>
                <th className="text-end">Saldo</th>
                <th>Usuário / motivo</th>
              </tr>
            </thead>
            <tbody>
              {dados.results.map((m) => {
                const positivo = TIPOS_ESTOQUE_POSITIVOS.has(m.tipo);
                return (
                  <tr key={m.id}>
                    <td className="text-nowrap">{formatarDataHora(m.realizado_em)}</td>
                    <td>{m.produto.nome}</td>
                    <td className="text-nowrap">
                      {NOME_TIPO_ESTOQUE[m.tipo]}
                      {m.venda && <small className="d-block text-secondary">venda #{m.venda}</small>}
                    </td>
                    <td className={`text-end ${positivo ? "texto-sucesso" : "texto-alerta"}`}>
                      {positivo ? "+" : "−"}
                      {m.quantidade_unidades}
                    </td>
                    <td className="text-end">{m.saldo_resultante_unidades}</td>
                    <td>
                      {m.usuario.nome}
                      {m.motivo && <small className="d-block text-secondary">{m.motivo}</small>}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      <Paginacao dados={dados} aoMudar={setPagina} desabilitado={carregando} />
    </section>
  );
}

// --- Página -------------------------------------------------------------------------------

export default function Estoque() {
  const { ehAdmin } = useAuth();
  const [busca, setBusca] = useState("");
  const [filtros, setFiltros] = useState({ ativo: "true", abaixo_minimo: "" });
  const [pagina, setPagina] = useState(1);
  const [selecionado, setSelecionado] = useState(null);
  const [movimentando, setMovimentando] = useState(false);
  const [aviso, setAviso] = useState("");
  const [versaoHistorico, setVersaoHistorico] = useState(0);
  const buscaAtrasada = useValorAtrasado(busca.trim());

  const carregarSaldos = useCallback(
    (signal) =>
      api
        .get("/estoque/", { params: semVazios({ ...filtros, busca: buscaAtrasada, page: pagina }), signal })
        .then((r) => r.data),
    [filtros, buscaAtrasada, pagina],
  );
  const { dados, erro, carregando, recarregar } = useApi(carregarSaldos);

  const filtrar = (campo) => (evento) => {
    const valor = evento.target.type === "checkbox" ? (evento.target.checked ? "true" : "") : evento.target.value;
    setFiltros((atual) => ({ ...atual, [campo]: valor }));
    setPagina(1);
  };

  function aoRegistrar(mensagem) {
    setMovimentando(false);
    setSelecionado(null);
    setAviso(mensagem);
    setVersaoHistorico((v) => v + 1);
    recarregar();
  }

  return (
    <div className={ehAdmin ? "pagina-grade" : ""}>
      <div className="area-principal">
        <section className="painel-cartao">
          <div className="cabecalho-pagina">
            <div>
              <span className="eyebrow">ESTOQUE</span>
              <h2>Saldos</h2>
            </div>
          </div>
          <div className="barra-filtros">
            <input
              type="search"
              className="form-control"
              placeholder="Buscar por nome ou código"
              aria-label="Buscar no estoque"
              value={busca}
              onChange={(e) => {
                setBusca(e.target.value);
                setPagina(1);
              }}
            />
            <select className="form-select" aria-label="Situação" value={filtros.ativo} onChange={filtrar("ativo")}>
              {OPCOES_ATIVO.map((o) => (
                <option key={o.valor} value={o.valor}>
                  {o.nome}
                </option>
              ))}
            </select>
            <div className="form-check">
              <input
                id="estoque-abaixo-minimo"
                className="form-check-input"
                type="checkbox"
                checked={filtros.abaixo_minimo === "true"}
                onChange={filtrar("abaixo_minimo")}
              />
              <label htmlFor="estoque-abaixo-minimo" className="form-check-label">
                Só abaixo do mínimo
              </label>
            </div>
          </div>

          {aviso && <div className="alert alert-success py-2">{aviso}</div>}
          {erro && <ErroCarregamento mensagem={erro} aoTentarDeNovo={recarregar} />}
          {!dados && carregando && <Carregando texto="Carregando saldos..." />}
          {dados && dados.results.length === 0 && <Vazio>Nenhum produto encontrado.</Vazio>}
          {dados && dados.results.length > 0 && (
            <div className={`table-responsive ${carregando ? "carregando-sobre" : ""}`}>
              <table className="table tabela-escura align-middle">
                <thead>
                  <tr>
                    <th>Produto</th>
                    <th>Categoria</th>
                    <th className="text-end">Saldo</th>
                    <th className="text-end">Mínimo</th>
                    {ehAdmin && <th aria-label="Ações" />}
                  </tr>
                </thead>
                <tbody>
                  {dados.results.map((p) => (
                    <tr
                      key={p.produto_id}
                      className={`${p.ativo ? "" : "linha-inativa"} ${selecionado?.produto_id === p.produto_id ? "linha-selecionada" : ""}`}
                    >
                      <td>
                        <strong>{p.nome}</strong>
                        {!p.ativo && <span className="badge text-bg-secondary ms-2">Inativo</span>}
                        <small className="d-block text-secondary">{p.codigo_interno}</small>
                      </td>
                      <td>{p.categoria}</td>
                      <td className={`text-end text-nowrap ${p.abaixo_do_minimo ? "texto-alerta" : ""}`}>
                        {descreverSaldo(p.estoque_atual_unidades, p.unidades_por_caixa)}
                        {p.abaixo_do_minimo && <small className="d-block">abaixo do mínimo</small>}
                      </td>
                      <td className="text-end">{p.estoque_minimo_unidades}</td>
                      {ehAdmin && (
                        <td className="text-end text-nowrap">
                          <button
                            type="button"
                            className="btn btn-sm btn-outline-warning me-1"
                            onClick={() => {
                              setSelecionado(p);
                              setMovimentando(true);
                              setAviso("");
                            }}
                          >
                            Movimentar
                          </button>
                          <button
                            type="button"
                            className="btn btn-sm btn-outline-secondary"
                            onClick={() => {
                              setSelecionado(p);
                              setMovimentando(false);
                            }}
                          >
                            Histórico
                          </button>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <Paginacao dados={dados} aoMudar={setPagina} desabilitado={carregando} />
        </section>

        {ehAdmin && (
          <Historico produto={selecionado} aoLimparProduto={() => setSelecionado(null)} versao={versaoHistorico} />
        )}
      </div>

      {ehAdmin && (
        <aside className="area-lateral">
          <section className="painel-cartao">
            {movimentando && selecionado ? (
              <Movimentar
                key={selecionado.produto_id}
                produto={selecionado}
                aoRegistrar={aoRegistrar}
                aoCancelar={() => setMovimentando(false)}
              />
            ) : (
              <>
                <h3 className="subtitulo mt-0">Entradas e ajustes</h3>
                <p className="text-secondary small mb-0">
                  Clique em <strong>Movimentar</strong> num produto para registrar uma entrada de mercadoria (em
                  unidades ou caixas) ou um ajuste com motivo. Vendas e cancelamentos movimentam o estoque sozinhos.
                </p>
              </>
            )}
          </section>
        </aside>
      )}
    </div>
  );
}
