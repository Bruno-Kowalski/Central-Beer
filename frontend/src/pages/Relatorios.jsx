import { useCallback, useMemo, useState } from "react";

import { listarCategorias } from "../api/catalogo";
import api from "../api/client";
import { mensagemDeErro } from "../api/erros";
import { Carregando, ErroCarregamento, Vazio } from "../components/Estado";
import { FORMAS, NOME_FORMA, NOME_STATUS_VENDA, OPCOES_ATIVO } from "../constantes";
import { useApi } from "../hooks/useApi";
import { useValorAtrasado } from "../hooks/useValorAtrasado";
import { baixarCsv } from "../utils/download";
import { formatarCentavos, formatarData, formatarDataHora, hojeISO } from "../utils/formatacao";
import { semVazios } from "../utils/parametros";

const ABAS = [
  { valor: "vendas", nome: "Vendas" },
  { valor: "estoque", nome: "Estoque" },
  { valor: "fechamento", nome: "Fechamento de caixa" },
];

const classeDiferenca = (valor) => (valor < 0 ? "texto-alerta" : valor > 0 ? "texto-sucesso" : "");

function Valor({ rotulo, valor, destaque }) {
  return (
    <div className="valor-resumo">
      <span>{rotulo}</span>
      <strong className={destaque || ""}>{valor}</strong>
    </div>
  );
}

/** Botão "Exportar CSV": baixa com o token (o arquivo vem do servidor, com os mesmos filtros). */
function ExportarCsv({ caminho, params, nomePadrao, desabilitado }) {
  const [baixando, setBaixando] = useState(false);
  const [erro, setErro] = useState("");

  async function exportar() {
    setBaixando(true);
    setErro("");
    try {
      await baixarCsv(caminho, params, nomePadrao);
    } catch (falha) {
      setErro(mensagemDeErro(falha, "Não foi possível gerar o CSV."));
    } finally {
      setBaixando(false);
    }
  }

  return (
    <span className="d-inline-flex flex-column align-items-end">
      <button type="button" className="btn btn-outline-warning btn-sm" onClick={exportar} disabled={baixando || desabilitado}>
        {baixando ? "Gerando..." : "Exportar CSV"}
      </button>
      {erro && <small className="texto-alerta mt-1">{erro}</small>}
    </span>
  );
}

// --- Vendas ---------------------------------------------------------------------------

function ResultadoVendas({ params }) {
  const carregar = useCallback(
    (signal) => api.get("/relatorios/vendas/", { params, signal }).then((r) => r.data),
    [params],
  );
  const { dados, erro, carregando, recarregar } = useApi(carregar);

  if (!dados && carregando) return <Carregando texto="Gerando o relatório..." />;
  if (erro && !dados) return <ErroCarregamento mensagem={erro} aoTentarDeNovo={recarregar} />;
  const { totais } = dados;

  return (
    <div className={carregando ? "carregando-sobre" : ""}>
      <div className="cabecalho-pagina">
        <p className="small text-secondary mb-0">
          {formatarData(dados.periodo.data_inicio)} a {formatarData(dados.periodo.data_fim)} · gerado em{" "}
          {formatarDataHora(dados.gerado_em)}
        </p>
        <ExportarCsv
          caminho="/relatorios/vendas/"
          params={params}
          nomePadrao={`relatorio-vendas-${hojeISO()}.csv`}
          desabilitado={!dados.vendas.length}
        />
      </div>
      {dados.mensagem && <Vazio>{dados.mensagem}</Vazio>}

      <div className="grade-valores">
        <Valor rotulo={`Vendas finalizadas (${totais.vendas_finalizadas})`} valor={formatarCentavos(totais.total_centavos)} destaque="texto-sucesso" />
        <Valor rotulo="Ticket médio" valor={formatarCentavos(totais.ticket_medio_centavos)} destaque="texto-marca" />
        <Valor
          rotulo={`Canceladas (${totais.vendas_canceladas})`}
          valor={formatarCentavos(totais.canceladas_total_centavos)}
          destaque={totais.vendas_canceladas ? "texto-alerta" : ""}
        />
        <Valor rotulo={`Descontos (${totais.vendas_com_desconto})`} valor={formatarCentavos(totais.descontos_centavos)} />
      </div>

      <h3 className="subtitulo">Por forma de pagamento</h3>
      <div className="grade-valores">
        {FORMAS.map((f) => (
          <Valor key={f.valor} rotulo={f.nome} valor={formatarCentavos(dados.por_forma[f.valor])} />
        ))}
      </div>

      {dados.por_produto.length > 0 && (
        <>
          <h3 className="subtitulo">Produtos mais vendidos</h3>
          <div className="table-responsive">
            <table className="table tabela-escura">
              <thead>
                <tr>
                  <th>Produto</th>
                  <th className="text-end">Unidades</th>
                  <th className="text-end">Total</th>
                </tr>
              </thead>
              <tbody>
                {dados.por_produto.map((p) => (
                  <tr key={p.produto_id}>
                    <td>
                      {p.nome}
                      <small className="d-block text-secondary">{p.codigo_interno}</small>
                    </td>
                    <td className="text-end">{p.unidades_vendidas}</td>
                    <td className="text-end">{formatarCentavos(p.total_centavos)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {dados.por_dia.length > 1 && (
        <>
          <h3 className="subtitulo">Por dia</h3>
          <div className="table-responsive">
            <table className="table tabela-escura">
              <thead>
                <tr>
                  <th>Data</th>
                  <th className="text-end">Vendas</th>
                  <th className="text-end">Total</th>
                </tr>
              </thead>
              <tbody>
                {dados.por_dia.map((d) => (
                  <tr key={d.data}>
                    <td>{formatarData(d.data)}</td>
                    <td className="text-end">{d.quantidade}</td>
                    <td className="text-end">{formatarCentavos(d.total_centavos)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {dados.vendas.length > 0 && (
        <>
          <h3 className="subtitulo">Vendas ({dados.vendas.length})</h3>
          <div className="table-responsive tabela-rolavel">
            <table className="table tabela-escura">
              <thead>
                <tr>
                  <th>#</th>
                  <th>Data</th>
                  <th>Atendente</th>
                  <th>Formas</th>
                  <th className="text-end">Total</th>
                  <th>Situação</th>
                </tr>
              </thead>
              <tbody>
                {dados.vendas.map((v) => (
                  <tr key={v.id} className={v.status === "CANCELADA" ? "linha-inativa" : ""}>
                    <td>{v.id}</td>
                    <td className="text-nowrap">{formatarDataHora(v.realizada_em)}</td>
                    <td>{v.atendente}</td>
                    <td>{v.formas_pagamento.map((f) => NOME_FORMA[f]).join(", ")}</td>
                    <td className="text-end text-nowrap">{formatarCentavos(v.total_centavos)}</td>
                    <td>
                      {NOME_STATUS_VENDA[v.status]}
                      {v.motivo_cancelamento && <small className="d-block text-secondary">{v.motivo_cancelamento}</small>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}

async function listarAtendentes(signal) {
  const { data } = await api.get("/usuarios/", { params: { page_size: 100, ordering: "nome" }, signal });
  return data.results;
}

function RelatorioVendas() {
  const [filtros, setFiltros] = useState(() => ({ data_inicio: hojeISO(), data_fim: hojeISO(), atendente: "", status: "" }));
  const usuarios = useApi(listarAtendentes);
  const periodoInvalido = Boolean(filtros.data_inicio && filtros.data_fim && filtros.data_inicio > filtros.data_fim);
  const params = useParamsEstaveis(JSON.stringify(semVazios(filtros)));

  const filtrar = (campo) => (evento) => setFiltros((atual) => ({ ...atual, [campo]: evento.target.value }));

  return (
    <>
      <div className="barra-filtros">
        <div>
          <label htmlFor="rel-de" className="form-label">
            De
          </label>
          <input id="rel-de" type="date" className="form-control" value={filtros.data_inicio} onChange={filtrar("data_inicio")} />
        </div>
        <div>
          <label htmlFor="rel-ate" className="form-label">
            Até
          </label>
          <input id="rel-ate" type="date" className="form-control" value={filtros.data_fim} onChange={filtrar("data_fim")} />
        </div>
        <div>
          <label htmlFor="rel-atendente" className="form-label">
            Atendente
          </label>
          <select id="rel-atendente" className="form-select" value={filtros.atendente} onChange={filtrar("atendente")}>
            <option value="">Todos</option>
            {(usuarios.dados ?? []).map((u) => (
              <option key={u.id} value={u.id}>
                {u.nome}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="rel-status" className="form-label">
            Lista de vendas
          </label>
          <select id="rel-status" className="form-select" value={filtros.status} onChange={filtrar("status")}>
            <option value="">Todas</option>
            <option value="FINALIZADA">Só finalizadas</option>
            <option value="CANCELADA">Só canceladas</option>
          </select>
        </div>
      </div>
      {periodoInvalido ? (
        <div className="alert alert-warning py-2">A data final não pode ser anterior à data inicial.</div>
      ) : (
        <ResultadoVendas params={params} />
      )}
    </>
  );
}

// --- Estoque --------------------------------------------------------------------------

function RelatorioEstoque() {
  const [filtros, setFiltros] = useState({ categoria: "", ativo: "true", abaixo_minimo: "" });
  const [busca, setBusca] = useState("");
  const buscaAtrasada = useValorAtrasado(busca.trim());
  const categorias = useApi(listarCategorias);
  const params = useParamsEstaveis(JSON.stringify(semVazios({ ...filtros, busca: buscaAtrasada })));

  const carregar = useCallback(
    (signal) => api.get("/relatorios/estoque/", { params, signal }).then((r) => r.data),
    [params],
  );
  const { dados, erro, carregando, recarregar } = useApi(carregar);

  const filtrar = (campo) => (evento) => {
    const valor = evento.target.type === "checkbox" ? (evento.target.checked ? "true" : "") : evento.target.value;
    setFiltros((atual) => ({ ...atual, [campo]: valor }));
  };

  return (
    <>
      <div className="barra-filtros">
        <input
          type="search"
          className="form-control"
          placeholder="Buscar produto"
          aria-label="Buscar produto"
          value={busca}
          onChange={(e) => setBusca(e.target.value)}
        />
        <select className="form-select" aria-label="Categoria" value={filtros.categoria} onChange={filtrar("categoria")}>
          <option value="">Todas as categorias</option>
          {(categorias.dados ?? []).map((c) => (
            <option key={c.id} value={c.id}>
              {c.nome}
            </option>
          ))}
        </select>
        <select className="form-select" aria-label="Situação" value={filtros.ativo} onChange={filtrar("ativo")}>
          {OPCOES_ATIVO.map((o) => (
            <option key={o.valor} value={o.valor}>
              {o.nome}
            </option>
          ))}
        </select>
        <div className="form-check">
          <input
            id="rel-abaixo-minimo"
            className="form-check-input"
            type="checkbox"
            checked={filtros.abaixo_minimo === "true"}
            onChange={filtrar("abaixo_minimo")}
          />
          <label htmlFor="rel-abaixo-minimo" className="form-check-label">
            Só abaixo do mínimo
          </label>
        </div>
      </div>

      {erro && <ErroCarregamento mensagem={erro} aoTentarDeNovo={recarregar} />}
      {!dados && carregando && <Carregando texto="Gerando o relatório..." />}
      {dados && (
        <div className={carregando ? "carregando-sobre" : ""}>
          <div className="cabecalho-pagina">
            <p className="small text-secondary mb-0">Gerado em {formatarDataHora(dados.gerado_em)}</p>
            <ExportarCsv
              caminho="/relatorios/estoque/"
              params={params}
              nomePadrao={`relatorio-estoque-${hojeISO()}.csv`}
              desabilitado={!dados.itens.length}
            />
          </div>
          <div className="grade-valores">
            <Valor rotulo="Produtos" valor={dados.totais.produtos} />
            <Valor rotulo="Unidades em estoque" valor={dados.totais.unidades_em_estoque.toLocaleString("pt-BR")} />
            <Valor rotulo="Valor em estoque" valor={formatarCentavos(dados.totais.valor_em_estoque_centavos)} destaque="texto-marca" />
            <Valor
              rotulo="Abaixo do mínimo"
              valor={dados.totais.abaixo_do_minimo}
              destaque={dados.totais.abaixo_do_minimo ? "texto-alerta" : ""}
            />
          </div>
          {dados.mensagem ? (
            <Vazio>{dados.mensagem}</Vazio>
          ) : (
            <div className="table-responsive tabela-rolavel mt-3">
              <table className="table tabela-escura">
                <thead>
                  <tr>
                    <th>Produto</th>
                    <th>Categoria</th>
                    <th className="text-end">Estoque</th>
                    <th className="text-end">Mínimo</th>
                    <th className="text-end">Preço</th>
                    <th className="text-end">Valor</th>
                  </tr>
                </thead>
                <tbody>
                  {dados.itens.map((i) => (
                    <tr key={i.produto_id} className={i.ativo ? "" : "linha-inativa"}>
                      <td>
                        {i.nome}
                        <small className="d-block text-secondary">{i.codigo_interno}</small>
                      </td>
                      <td>{i.categoria}</td>
                      <td className={`text-end ${i.abaixo_do_minimo ? "texto-alerta" : ""}`}>{i.estoque_atual_unidades}</td>
                      <td className="text-end">{i.estoque_minimo_unidades}</td>
                      <td className="text-end text-nowrap">{formatarCentavos(i.preco_unitario_centavos)}</td>
                      <td className="text-end text-nowrap">{formatarCentavos(i.valor_em_estoque_centavos)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </>
  );
}

// --- Fechamento de caixa -----------------------------------------------------------------

async function listarCaixas(signal) {
  const { data } = await api.get("/caixas/", { params: { page_size: 50 }, signal });
  return data.results;
}

function ResultadoFechamento({ caixaId }) {
  const carregar = useCallback(
    (signal) => api.get(`/relatorios/caixas/${caixaId}/fechamento/`, { signal }).then((r) => r.data),
    [caixaId],
  );
  const { dados, erro, carregando, recarregar } = useApi(carregar);

  if (!dados && carregando) return <Carregando texto="Gerando o relatório..." />;
  if (erro && !dados) return <ErroCarregamento mensagem={erro} aoTentarDeNovo={recarregar} />;
  const { resumo } = dados;
  const caixa = resumo.caixa;
  const aberto = caixa.status === "ABERTO";

  return (
    <div className={carregando ? "carregando-sobre" : ""}>
      <div className="cabecalho-pagina">
        <p className="small text-secondary mb-0">
          Aberto em {formatarDataHora(caixa.aberto_em)} por {caixa.operador_abertura.nome}
          {caixa.fechado_em && ` · fechado em ${formatarDataHora(caixa.fechado_em)} por ${caixa.operador_fechamento?.nome}`}
        </p>
        <ExportarCsv caminho={`/relatorios/caixas/${caixaId}/fechamento/`} params={{}} nomePadrao={`fechamento-caixa-${caixaId}.csv`} />
      </div>
      {aberto && (
        <div className="alert alert-warning py-2">Este caixa ainda está aberto: o conferido e a diferença aparecem depois do fechamento.</div>
      )}
      <div className="grade-valores">
        <Valor rotulo="Valor inicial" valor={formatarCentavos(resumo.valor_inicial_centavos)} />
        <Valor rotulo={`Vendas (${resumo.vendas.quantidade})`} valor={formatarCentavos(resumo.vendas.total_centavos)} destaque="texto-sucesso" />
        <Valor rotulo="Reforços" valor={formatarCentavos(resumo.reforcos_centavos)} />
        <Valor rotulo="Retiradas" valor={formatarCentavos(resumo.retiradas_centavos)} />
        <Valor
          rotulo={`Cancelamentos (${resumo.cancelamentos.quantidade})`}
          valor={formatarCentavos(resumo.cancelamentos.total_centavos)}
          destaque={resumo.cancelamentos.quantidade ? "texto-alerta" : ""}
        />
      </div>

      <div className="table-responsive mt-3">
        <table className="table tabela-escura">
          <thead>
            <tr>
              <th>Forma</th>
              <th className="text-end">Vendas</th>
              <th className="text-end">Esperado</th>
              <th className="text-end">Conferido</th>
              <th className="text-end">Diferença</th>
            </tr>
          </thead>
          <tbody>
            {dados.formas.map((f) => (
              <tr key={f.forma_pagamento}>
                <td>{NOME_FORMA[f.forma_pagamento]}</td>
                <td className="text-end">{formatarCentavos(f.vendas_centavos)}</td>
                <td className="text-end">{formatarCentavos(f.esperado_centavos)}</td>
                <td className="text-end">{formatarCentavos(f.conferido_centavos)}</td>
                <td className={`text-end ${classeDiferenca(f.diferenca_centavos)}`}>{formatarCentavos(f.diferenca_centavos)}</td>
              </tr>
            ))}
          </tbody>
          {dados.diferenca_total_centavos !== null && (
            <tfoot>
              <tr>
                <th colSpan={4}>Diferença total</th>
                <th className={`text-end ${classeDiferenca(dados.diferenca_total_centavos)}`}>
                  {formatarCentavos(dados.diferenca_total_centavos)}
                </th>
              </tr>
            </tfoot>
          )}
        </table>
      </div>

      <h3 className="subtitulo">Retiradas e reforços</h3>
      {dados.movimentacoes.length === 0 ? (
        <Vazio>Nenhuma movimentação neste caixa.</Vazio>
      ) : (
        <ul className="lista-simples">
          {dados.movimentacoes.map((m) => (
            <li key={m.id}>
              <div>
                <strong className={m.tipo === "RETIRADA" ? "texto-alerta" : "texto-sucesso"}>
                  {m.tipo === "RETIRADA" ? "−" : "+"} {formatarCentavos(m.valor_centavos)}
                </strong>
                <span>{m.motivo}</span>
              </div>
              <small>
                {formatarDataHora(m.realizado_em)} · {m.usuario.nome}
              </small>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function RelatorioFechamento() {
  const caixas = useApi(listarCaixas);
  const [escolhido, setEscolhido] = useState("");
  const caixaId = escolhido || (caixas.dados?.[0]?.id ?? "");

  if (!caixas.dados && caixas.carregando) return <Carregando texto="Carregando caixas..." />;
  if (caixas.erro && !caixas.dados) return <ErroCarregamento mensagem={caixas.erro} aoTentarDeNovo={caixas.recarregar} />;
  if (!caixas.dados.length) return <Vazio>Nenhum caixa foi aberto ainda.</Vazio>;

  return (
    <>
      <div className="barra-filtros">
        <div>
          <label htmlFor="rel-caixa" className="form-label">
            Caixa
          </label>
          <select id="rel-caixa" className="form-select" value={caixaId} onChange={(e) => setEscolhido(e.target.value)}>
            {caixas.dados.map((c) => (
              <option key={c.id} value={c.id}>
                #{c.id} · {formatarDataHora(c.aberto_em)} · {c.status === "ABERTO" ? "aberto" : "fechado"}
              </option>
            ))}
          </select>
        </div>
      </div>
      <ResultadoFechamento key={caixaId} caixaId={caixaId} />
    </>
  );
}

// --- Página ---------------------------------------------------------------------

/** Objeto de parâmetros que só troca de identidade quando os filtros mudam de verdade. */
function useParamsEstaveis(chave) {
  return useMemo(() => JSON.parse(chave), [chave]);
}

export default function Relatorios() {
  const [aba, setAba] = useState("vendas");

  return (
    <section className="painel-cartao">
      <div className="cabecalho-pagina">
        <div>
          <span className="eyebrow">RELATÓRIOS</span>
          <h2>{ABAS.find((a) => a.valor === aba).nome}</h2>
        </div>
      </div>
      <div className="btn-group mb-3 abas" role="tablist" aria-label="Relatórios">
        {ABAS.map((a) => (
          <button
            key={a.valor}
            type="button"
            role="tab"
            aria-selected={aba === a.valor}
            className={`btn btn-sm ${aba === a.valor ? "btn-primary" : "btn-outline-secondary"}`}
            onClick={() => setAba(a.valor)}
          >
            {a.nome}
          </button>
        ))}
      </div>
      {aba === "vendas" && <RelatorioVendas />}
      {aba === "estoque" && <RelatorioEstoque />}
      {aba === "fechamento" && <RelatorioFechamento />}
    </section>
  );
}
