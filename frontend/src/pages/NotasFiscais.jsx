import { useCallback, useState } from "react";
import { Link } from "react-router-dom";

import api from "../api/client";
import { mensagemDeErro } from "../api/erros";
import { Carregando, ErroCarregamento, Vazio } from "../components/Estado";
import Paginacao from "../components/Paginacao";
import { statusNota } from "../constantes";
import { useApi } from "../hooks/useApi";
import { useValorAtrasado } from "../hooks/useValorAtrasado";
import { formatarCentavos, formatarDataHora, hojeISO } from "../utils/formatacao";
import { formatarChave, linkSeguro } from "../utils/notaFiscal";
import { semVazios } from "../utils/parametros";

/** Abas da tela: a chave é o filtro `situacao` da API ("" = todas). */
const ABAS = [
  { valor: "pendentes", nome: "Pendentes" },
  { valor: "autorizadas", nome: "Autorizadas" },
  { valor: "canceladas", nome: "Canceladas" },
  { valor: "rejeitadas", nome: "Rejeitadas" },
  { valor: "descartadas", nome: "Descartadas" },
  { valor: "", nome: "Todas" },
];

const PODE_ENVIAR = new Set(["PENDENTE", "ERRO_COMUNICACAO", "REJEITADA", "PROCESSANDO"]);

async function carregarConfiguracao(signal) {
  return (await api.get("/notas-fiscais/configuracao/", { signal })).data;
}

/** Prazo de cancelamento de uma nota autorizada (30 min após a autorização). */
function PrazoCancelamento({ nota }) {
  if (nota.status !== "AUTORIZADA" || !nota.cancelavel_ate) return <span className="text-secondary">—</span>;
  return nota.cancelavel ? (
    <span className="texto-marca">até {formatarDataHora(nota.cancelavel_ate).slice(-5)}</span>
  ) : (
    <span className="text-secondary">encerrado</span>
  );
}

function LinhaNota({ nota, aoAtualizar }) {
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState("");
  const status = statusNota(nota.status);

  async function enviar() {
    setEnviando(true);
    setErro("");
    try {
      await api.post(`/notas-fiscais/${nota.id}/transmitir/`);
    } catch (falha) {
      setErro(mensagemDeErro(falha, "Não foi possível enviar a NFC-e."));
    } finally {
      setEnviando(false);
      aoAtualizar();
    }
  }

  return (
    <tr>
      <td className="text-nowrap">
        {nota.numero ? (
          <strong>
            Nº {nota.numero} <small className="text-secondary">série {nota.serie}</small>
          </strong>
        ) : (
          <span className="text-secondary">sem número</span>
        )}
        {nota.chave && <small className="d-block chave-acesso chave-curta">{formatarChave(nota.chave)}</small>}
      </td>
      <td className="text-nowrap">
        <Link to={`/vendas?venda=${nota.venda}`}>Venda #{nota.venda}</Link>
        <small className="d-block text-secondary">{formatarDataHora(nota.criada_em)}</small>
      </td>
      <td className="text-end text-nowrap">{formatarCentavos(nota.venda_total_centavos)}</td>
      <td>
        <span className={`badge ${status.classe}`}>{status.nome}</span>
        {nota.mensagem && nota.status !== "AUTORIZADA" && <small className="d-block text-secondary">{nota.mensagem}</small>}
        {erro && <small className="d-block texto-alerta">{erro}</small>}
      </td>
      <td className="text-nowrap small">
        <PrazoCancelamento nota={nota} />
      </td>
      <td className="text-end text-nowrap">
        {PODE_ENVIAR.has(nota.status) && nota.venda_status === "FINALIZADA" && (
          <button type="button" className="btn btn-sm btn-outline-warning" onClick={enviar} disabled={enviando}>
            {enviando ? "Enviando..." : nota.tentativas ? "Reenviar" : "Enviar"}
          </button>
        )}
        {linkSeguro(nota.url_danfe) && (
          <a href={nota.url_danfe} target="_blank" rel="noopener noreferrer" className="btn btn-sm btn-link">
            DANFE
          </a>
        )}
      </td>
    </tr>
  );
}

export default function NotasFiscais() {
  const [aba, setAba] = useState("pendentes");
  const [periodo, setPeriodo] = useState(() => ({ data_inicio: hojeISO(), data_fim: hojeISO() }));
  const [busca, setBusca] = useState("");
  const [pagina, setPagina] = useState(1);
  const [lote, setLote] = useState({ enviando: false, resultado: null, erro: "" });
  const buscaAtrasada = useValorAtrasado(busca.trim());
  const configuracao = useApi(carregarConfiguracao).dados;

  const carregarNotas = useCallback(
    (signal) =>
      api
        .get("/notas-fiscais/", {
          params: semVazios({ ...periodo, situacao: aba, busca: buscaAtrasada, page: pagina }),
          signal,
        })
        .then((r) => r.data),
    [periodo, aba, buscaAtrasada, pagina],
  );
  const notas = useApi(carregarNotas);
  const carregarContagem = useCallback(
    (signal) => api.get("/notas-fiscais/contagem/", { params: semVazios(periodo), signal }).then((r) => r.data),
    [periodo],
  );
  const contagem = useApi(carregarContagem);

  function atualizar() {
    notas.recarregar();
    contagem.recarregar();
  }

  async function enviarPendentes() {
    setLote({ enviando: true, resultado: null, erro: "" });
    try {
      const { data } = await api.post("/notas-fiscais/transmitir-pendentes/");
      setLote({ enviando: false, resultado: data, erro: "" });
    } catch (falha) {
      setLote({ enviando: false, resultado: null, erro: mensagemDeErro(falha) });
    }
    atualizar();
  }

  const mudarPeriodo = (campo) => (evento) => {
    setPeriodo((atual) => ({ ...atual, [campo]: evento.target.value }));
    setPagina(1);
  };
  const lista = notas.dados;
  const pendentes = contagem.dados?.pendentes ?? 0;

  return (
    <section className="painel-cartao">
      <div className="cabecalho-pagina">
        <div>
          <span className="eyebrow">NFC-E</span>
          <h2>Notas fiscais</h2>
          {configuracao && !configuracao.com_valor_fiscal && (
            <p className="small texto-marca mb-0 mt-1">{configuracao.descricao}: as notas não têm validade fiscal.</p>
          )}
        </div>
        <div className="d-flex flex-wrap gap-2">
          <button type="button" className="btn btn-sm btn-outline-secondary" onClick={atualizar} disabled={notas.carregando}>
            Atualizar
          </button>
          <button type="button" className="btn btn-sm btn-primary" onClick={enviarPendentes} disabled={lote.enviando}>
            {lote.enviando ? "Enviando pendentes..." : "Enviar pendentes"}
          </button>
        </div>
      </div>

      {lote.resultado && (
        <div className={`alert py-2 ${lote.resultado.pendentes ? "alert-warning" : "alert-success"}`}>
          {lote.resultado.processadas === 0
            ? "Nenhuma nota aguardando envio."
            : `${lote.resultado.autorizadas} autorizada(s), ${lote.resultado.rejeitadas} rejeitada(s), ` +
              `${lote.resultado.pendentes} ainda pendente(s).`}
          {lote.resultado.restantes > 0 && ` Restam ${lote.resultado.restantes} nota(s) não autorizadas.`}
        </div>
      )}
      {lote.erro && <div className="alert alert-danger py-2">{lote.erro}</div>}

      <div className="abas-notas mb-3" role="tablist" aria-label="Situação das notas">
        {ABAS.map((a) => {
          const quantidade = a.valor ? contagem.dados?.[a.valor] : contagem.dados?.total;
          return (
            <button
              key={a.valor || "todas"}
              type="button"
              role="tab"
              aria-selected={aba === a.valor}
              className={`btn btn-sm ${aba === a.valor ? "btn-primary" : "btn-outline-secondary"}`}
              onClick={() => {
                setAba(a.valor);
                setPagina(1);
              }}
            >
              {a.nome}
              {quantidade !== undefined && (
                <span className={`contador ${a.valor === "pendentes" && quantidade ? "contador-alerta" : ""}`}>
                  {quantidade}
                </span>
              )}
            </button>
          );
        })}
      </div>

      <div className="barra-filtros">
        <div>
          <label htmlFor="notas-de" className="form-label">
            De
          </label>
          <input id="notas-de" type="date" className="form-control" value={periodo.data_inicio} onChange={mudarPeriodo("data_inicio")} />
        </div>
        <div>
          <label htmlFor="notas-ate" className="form-label">
            Até
          </label>
          <input id="notas-ate" type="date" className="form-control" value={periodo.data_fim} onChange={mudarPeriodo("data_fim")} />
        </div>
        <div>
          <label htmlFor="notas-busca" className="form-label">
            Buscar
          </label>
          <input
            id="notas-busca"
            type="search"
            className="form-control"
            placeholder="Nº da nota, chave ou #venda"
            value={busca}
            onChange={(e) => {
              setBusca(e.target.value);
              setPagina(1);
            }}
          />
        </div>
      </div>

      {aba === "pendentes" && pendentes > 0 && (
        <p className="small text-secondary">
          Notas que ainda não chegaram à SEFAZ (falha de conexão, Focus fora do ar ou cadastro incompleto). A venda já
          vale; envie a nota assim que possível.
        </p>
      )}
      {notas.erro && <ErroCarregamento mensagem={notas.erro} aoTentarDeNovo={notas.recarregar} />}
      {!lista && notas.carregando && <Carregando texto="Carregando notas..." />}
      {lista && lista.results.length === 0 && <Vazio>Nenhuma nota nesta situação no período.</Vazio>}
      {lista && lista.results.length > 0 && (
        <div className={`table-responsive ${notas.carregando ? "carregando-sobre" : ""}`}>
          <table className="table tabela-escura align-middle">
            <thead>
              <tr>
                <th>Nota</th>
                <th>Venda</th>
                <th className="text-end">Valor</th>
                <th>Situação</th>
                <th>Cancelamento</th>
                <th aria-label="Ações" />
              </tr>
            </thead>
            <tbody>
              {lista.results.map((nota) => (
                <LinhaNota key={nota.id} nota={nota} aoAtualizar={atualizar} />
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Paginacao dados={lista} aoMudar={setPagina} desabilitado={notas.carregando} />
      <p className="small text-secondary mt-3 mb-0">
        Uma NFC-e autorizada só pode ser cancelada até 30 minutos após a autorização, cancelando a venda na tela
        Vendas. Depois desse prazo, nem a nota nem a venda podem ser canceladas.
      </p>
    </section>
  );
}
