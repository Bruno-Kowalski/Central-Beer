import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import api from "../api/client";
import { codigoDeErro, mensagemDeErro } from "../api/erros";
import CampoDinheiro from "../components/CampoDinheiro";
import { Carregando, ErroCarregamento } from "../components/Estado";
import { FORMAS, NOME_FORMA } from "../constantes";
import { useApi } from "../hooks/useApi";
import { centavosParaTexto, formatarCentavos, formatarDataHora } from "../utils/formatacao";
import {
  MODO_CAIXA,
  MODO_UNIDADE,
  adicionarAoCarrinho,
  alterarQuantidade,
  corpoDaVenda,
  faltaPagar,
  montarPagamento,
  pareceCodigoDeBarras,
  produtosSemEstoque,
  subtotalDoItem,
  totalDoCarrinho,
  totalPago,
  trocoDe,
  trocoTotal,
  unidadesDoItem,
} from "../utils/pdv";
import { gerarUid } from "../utils/uid";

async function carregarCaixaAtual() {
  try {
    return (await api.get("/caixas/atual/")).data;
  } catch (erro) {
    if (erro.response?.status === 404) return null;
    throw erro;
  }
}

// --- Busca de produtos ---------------------------------------------------------

function BuscaProdutos({ aoAdicionar }) {
  const [termo, setTermo] = useState("");
  const [resultado, setResultado] = useState({ termo: "", itens: [], erro: "" });
  const [aviso, setAviso] = useState("");
  const campo = useRef(null);
  const termoLimpo = termo.trim();

  // Busca por nome/código com atraso (300 ms) enquanto o atendente digita.
  useEffect(() => {
    if (termoLimpo.length < 2 || pareceCodigoDeBarras(termoLimpo)) return undefined;
    // Cancela a busca anterior quando o atendente continua digitando.
    const controle = new AbortController();
    const temporizador = setTimeout(async () => {
      try {
        const { data } = await api.get("/produtos/", {
          params: { busca: termoLimpo, ativo: true, page_size: 8 },
          signal: controle.signal,
        });
        setResultado({ termo: termoLimpo, itens: data.results, erro: "" });
      } catch (erro) {
        if (!controle.signal.aborted) setResultado({ termo: termoLimpo, itens: [], erro: mensagemDeErro(erro) });
      }
    }, 300);
    return () => {
      controle.abort();
      clearTimeout(temporizador);
    };
  }, [termoLimpo]);

  function adicionar(produto, modo) {
    aoAdicionar(produto, modo);
    setTermo("");
    setAviso(`${produto.nome} adicionado (${modo === MODO_CAIXA ? "caixa" : "unidade"}).`);
    campo.current?.focus();
  }

  // Enter: código de barras (leitor) adiciona 1 unidade direto; senão, adiciona o único resultado.
  async function aoTeclar(evento) {
    if (evento.key !== "Enter") return;
    evento.preventDefault();
    if (pareceCodigoDeBarras(termoLimpo)) {
      try {
        const { data } = await api.get(`/produtos/codigo-barras/${encodeURIComponent(termoLimpo)}/`);
        adicionar(data, MODO_UNIDADE);
      } catch (erro) {
        setAviso(erro.response?.status === 404 ? "Nenhum produto ativo com este código de barras." : mensagemDeErro(erro));
      }
      return;
    }
    if (resultado.termo === termoLimpo && resultado.itens.length === 1) adicionar(resultado.itens[0], MODO_UNIDADE);
  }

  const buscavel = termoLimpo.length >= 2 && !pareceCodigoDeBarras(termoLimpo);
  const buscando = buscavel && resultado.termo !== termoLimpo;
  const mostrarResultados = buscavel && resultado.termo === termoLimpo;

  return (
    <section className="painel-cartao">
      <label htmlFor="busca-produto" className="form-label">
        Produto (nome, código ou código de barras)
      </label>
      <input
        id="busca-produto"
        ref={campo}
        className="form-control form-control-lg"
        placeholder="Digite ou passe o leitor de código de barras"
        autoComplete="off"
        autoFocus
        value={termo}
        onChange={(e) => {
          setTermo(e.target.value);
          setAviso("");
        }}
        onKeyDown={aoTeclar}
      />
      <div className="form-text" aria-live="polite">
        {buscando ? "Buscando..." : aviso || "Enter adiciona 1 unidade quando houver um único resultado."}
      </div>

      {mostrarResultados && (
        <div className="resultados-busca">
          {resultado.erro && <div className="alert alert-danger py-2 mb-0">{resultado.erro}</div>}
          {!resultado.erro && resultado.itens.length === 0 && <p className="text-secondary small mb-0">Nenhum produto ativo encontrado.</p>}
          {resultado.itens.map((produto) => (
            <div key={produto.id} className="resultado-produto">
              <div>
                <strong>{produto.nome}</strong>
                <small>
                  {produto.codigo_interno}
                  {produto.apresentacao && ` · ${produto.apresentacao}`} · estoque {produto.estoque_atual_unidades} un.
                </small>
                <span className="texto-marca">{formatarCentavos(produto.preco_unitario_centavos)} / un.</span>
              </div>
              <div className="d-flex gap-2 flex-shrink-0">
                <button type="button" className="btn btn-sm btn-primary" onClick={() => adicionar(produto, MODO_UNIDADE)}>
                  + Unidade
                </button>
                {produto.unidades_por_caixa > 1 && (
                  <button type="button" className="btn btn-sm btn-outline-warning" onClick={() => adicionar(produto, MODO_CAIXA)}>
                    + Caixa ({produto.unidades_por_caixa})
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

// --- Carrinho -----------------------------------------------------------------------

function Carrinho({ carrinho, aoAlterar }) {
  const semEstoque = new Set(produtosSemEstoque(carrinho));

  if (carrinho.length === 0) {
    return (
      <section className="painel-cartao carrinho-vazio">
        <p className="text-secondary mb-0">O carrinho está vazio. Busque um produto para começar.</p>
      </section>
    );
  }

  return (
    <section className="painel-cartao">
      <h3 className="subtitulo mt-0">Carrinho</h3>
      <ul className="lista-carrinho">
        {carrinho.map((item) => (
          <li key={item.chave} className={semEstoque.has(item.produto.id) ? "sem-estoque" : ""}>
            <div className="item-info">
              <strong>{item.produto.nome}</strong>
              <small>
                {item.modo === MODO_CAIXA ? `Caixa com ${item.produto.unidades_por_caixa} un.` : "Unidade"} ·{" "}
                {formatarCentavos(item.produto.preco_unitario_centavos)} / un. · {unidadesDoItem(item)} un.
              </small>
              {semEstoque.has(item.produto.id) && (
                <small className="texto-alerta">Quantidade maior que o estoque ({item.produto.estoque_atual_unidades} un.)</small>
              )}
            </div>
            <div className="item-quantidade" role="group" aria-label={`Quantidade de ${item.produto.nome}`}>
              <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => aoAlterar(item.chave, item.quantidade - 1)} aria-label="Diminuir">
                −
              </button>
              <input
                className="form-control form-control-sm text-center"
                inputMode="numeric"
                value={item.quantidade}
                onChange={(e) => {
                  const numero = Number.parseInt(e.target.value, 10);
                  if (Number.isInteger(numero) && numero > 0) aoAlterar(item.chave, numero);
                }}
                aria-label="Quantidade"
              />
              <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => aoAlterar(item.chave, item.quantidade + 1)} aria-label="Aumentar">
                +
              </button>
            </div>
            <strong className="item-subtotal">{formatarCentavos(subtotalDoItem(item))}</strong>
            <button type="button" className="btn btn-sm btn-link texto-alerta" onClick={() => aoAlterar(item.chave, 0)} aria-label={`Remover ${item.produto.nome}`}>
              Remover
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}

// --- Pagamento -------------------------------------------------------------------------

function Pagamento({ total, pagamentos, aoAdicionar, aoRemover }) {
  const falta = faltaPagar(total, pagamentos);
  const [forma, setForma] = useState("PIX");
  const [valor, setValor] = useState({ texto: "", centavos: null });
  const [recebido, setRecebido] = useState({ texto: "", centavos: null });
  const [erro, setErro] = useState("");

  // Campo vazio = paga o restante.
  const aplicado = valor.texto.trim() === "" ? falta : valor.centavos;

  function lancar(evento) {
    evento.preventDefault();
    const { pagamento, erro: problema } = montarPagamento(
      { forma, aplicado, recebido: recebido.texto.trim() === "" ? null : recebido.centavos },
      falta,
    );
    if (problema) {
      setErro(problema);
      return;
    }
    aoAdicionar(pagamento);
    setValor({ texto: "", centavos: null });
    setRecebido({ texto: "", centavos: null });
    setErro("");
  }

  return (
    <section className="painel-cartao">
      <div className="totais-venda">
        <div>
          <span>Total</span>
          <strong>{formatarCentavos(total)}</strong>
        </div>
        <div>
          <span>Pago</span>
          <strong>{formatarCentavos(totalPago(pagamentos))}</strong>
        </div>
        <div className={falta > 0 ? "falta" : falta < 0 ? "excesso" : "quitado"}>
          <span>{falta < 0 ? "Pago a mais" : "Falta pagar"}</span>
          <strong>{formatarCentavos(Math.abs(falta))}</strong>
        </div>
      </div>

      {falta < 0 && (
        <div className="alert alert-warning py-2">O carrinho diminuiu: remova algum pagamento para ajustar ao total.</div>
      )}

      {pagamentos.length > 0 && (
        <ul className="lista-pagamentos">
          {pagamentos.map((p, indice) => (
            <li key={`${p.forma}-${indice}`}>
              <span>
                <strong>{NOME_FORMA[p.forma]}</strong> {formatarCentavos(p.valor_aplicado_centavos)}
                {p.forma === "DINHEIRO" && trocoDe(p) > 0 && (
                  <small> · recebido {formatarCentavos(p.valor_recebido_centavos)} · troco {formatarCentavos(trocoDe(p))}</small>
                )}
              </span>
              <button type="button" className="btn btn-sm btn-link texto-alerta" onClick={() => aoRemover(indice)}>
                Remover
              </button>
            </li>
          ))}
        </ul>
      )}

      {falta > 0 && total > 0 && (
        <form onSubmit={lancar} noValidate className="form-pagamento">
          <div className="formas-pagamento" role="group" aria-label="Forma de pagamento">
            {FORMAS.map((f) => (
              <button
                key={f.valor}
                type="button"
                className={`btn btn-sm ${forma === f.valor ? "btn-primary" : "btn-outline-secondary"}`}
                onClick={() => {
                  setForma(f.valor);
                  setErro("");
                }}
                aria-pressed={forma === f.valor}
              >
                {f.nome}
              </button>
            ))}
          </div>
          <div className="row g-2">
            <div className={forma === "DINHEIRO" ? "col-6" : "col-12"}>
              <label htmlFor="pag-valor" className="form-label">
                Valor
              </label>
              <CampoDinheiro
                id="pag-valor"
                texto={valor.texto}
                aoMudar={(novo) => {
                  setValor(novo);
                  setErro("");
                }}
                placeholder={centavosParaTexto(falta)}
              />
            </div>
            {forma === "DINHEIRO" && (
              <div className="col-6">
                <label htmlFor="pag-recebido" className="form-label">
                  Recebido
                </label>
                <CampoDinheiro
                  id="pag-recebido"
                  texto={recebido.texto}
                  aoMudar={(novo) => {
                    setRecebido(novo);
                    setErro("");
                  }}
                  placeholder={centavosParaTexto(aplicado ?? 0)}
                />
              </div>
            )}
          </div>
          {forma === "DINHEIRO" && recebido.centavos > 0 && aplicado > 0 && recebido.centavos >= aplicado && (
            <div className="form-text texto-sucesso">Troco: {formatarCentavos(recebido.centavos - aplicado)}</div>
          )}
          <button type="submit" className="btn btn-outline-warning w-100 mt-2">
            Lançar {NOME_FORMA[forma]} {aplicado > 0 ? formatarCentavos(aplicado) : ""}
          </button>
          {erro && <div className="text-danger small mt-2">{erro}</div>}
        </form>
      )}
    </section>
  );
}

// --- Comprovante -------------------------------------------------------------------------

function Comprovante({ venda, repetida, aoNovaVenda }) {
  return (
    <section className="painel-cartao painel-destaque comprovante">
      <span className="eyebrow">VENDA #{venda.id} {repetida ? "JÁ REGISTRADA" : "FINALIZADA"}</span>
      <h2>{formatarCentavos(venda.total_centavos)}</h2>
      {venda.troco_centavos > 0 && <p className="troco-destaque">Troco: {formatarCentavos(venda.troco_centavos)}</p>}
      <p className="text-secondary small">
        {formatarDataHora(venda.realizada_em)} · {venda.atendente.nome}
      </p>
      {repetida && (
        <div className="alert alert-warning py-2">
          Esta operação já tinha sido registrada (reenvio). Nenhuma venda duplicada foi criada.
        </div>
      )}
      <ul className="lista-simples">
        {venda.itens.map((item) => (
          <li key={item.id}>
            <div>
              <strong>{item.produto_nome}</strong>
              <span>
                {item.quantidade} {item.modo_venda === MODO_CAIXA ? `caixa(s) de ${item.unidades_por_caixa_snapshot}` : "un."}
              </span>
            </div>
            <small>{formatarCentavos(item.subtotal_centavos)}</small>
          </li>
        ))}
      </ul>
      <ul className="lista-pagamentos">
        {venda.pagamentos.map((p, i) => (
          <li key={`${p.forma}-${i}`}>
            <span>
              <strong>{NOME_FORMA[p.forma]}</strong> {formatarCentavos(p.valor_aplicado_centavos)}
            </span>
          </li>
        ))}
      </ul>
      <button type="button" className="btn btn-primary w-100" onClick={aoNovaVenda} autoFocus>
        Nova venda
      </button>
    </section>
  );
}

// --- Página ---------------------------------------------------------------------------

export default function Pdv() {
  const caixa = useApi(carregarCaixaAtual);
  const [carrinho, setCarrinho] = useState([]);
  const [pagamentos, setPagamentos] = useState([]);
  const [finalizando, setFinalizando] = useState(false);
  const [erro, setErro] = useState({ mensagem: "", detalhes: [] });
  const [concluida, setConcluida] = useState(null);
  // Um UUID por tentativa de finalização: reenviar a MESMA tentativa (ex.: queda de rede)
  // reaproveita o UUID e o servidor não duplica a venda. Mudou carrinho/pagamento → nova tentativa.
  const operacaoUid = useRef(null);

  const total = totalDoCarrinho(carrinho);
  const falta = faltaPagar(total, pagamentos);
  const semEstoque = produtosSemEstoque(carrinho).length > 0;
  const podeFinalizar = carrinho.length > 0 && pagamentos.length > 0 && falta === 0 && !finalizando;

  function mudou() {
    operacaoUid.current = null;
    setErro({ mensagem: "", detalhes: [] });
  }

  function novaVenda() {
    operacaoUid.current = null;
    setCarrinho([]);
    setPagamentos([]);
    setConcluida(null);
    setErro({ mensagem: "", detalhes: [] });
  }

  async function finalizar() {
    if (!podeFinalizar) return;
    if (!operacaoUid.current) operacaoUid.current = gerarUid();
    setFinalizando(true);
    setErro({ mensagem: "", detalhes: [] });
    try {
      const resposta = await api.post("/vendas/", corpoDaVenda(operacaoUid.current, carrinho, pagamentos));
      setConcluida({ venda: resposta.data, repetida: resposta.status === 200 });
      operacaoUid.current = null;
    } catch (falha) {
      const semResposta = !falha.response;
      setErro({
        mensagem: semResposta
          ? `${mensagemDeErro(falha)} Pode finalizar de novo com segurança: a mesma operação não gera venda duplicada.`
          : mensagemDeErro(falha, "Não foi possível finalizar a venda."),
        detalhes: [].concat(falha.response?.data?.erros?.itens || [], falha.response?.data?.erros?.pagamentos || []),
      });
      if (codigoDeErro(falha) === "caixa_nao_aberto") caixa.recarregar();
    } finally {
      setFinalizando(false);
    }
  }

  if (caixa.carregando && caixa.dados === null && !caixa.erro) return <Carregando texto="Verificando o caixa..." />;
  if (caixa.erro && caixa.dados === null) return <ErroCarregamento mensagem={caixa.erro} aoTentarDeNovo={caixa.recarregar} />;
  if (!caixa.dados && !concluida) {
    return (
      <section className="estado-vazio">
        <span className="eyebrow erro">CAIXA FECHADO</span>
        <h1>Abra o caixa para registrar vendas.</h1>
        <p>O PDV só funciona com um caixa aberto.</p>
        <Link to="/caixa" className="btn btn-primary btn-sm">
          Ir para o caixa
        </Link>
      </section>
    );
  }
  if (concluida) return <Comprovante venda={concluida.venda} repetida={concluida.repetida} aoNovaVenda={novaVenda} />;

  return (
    <div className="pagina-grade pdv">
      <div className="area-principal">
        <BuscaProdutos
          aoAdicionar={(produto, modo) => {
            setCarrinho((atual) => adicionarAoCarrinho(atual, produto, modo));
            mudou();
          }}
        />
        <Carrinho
          carrinho={carrinho}
          aoAlterar={(chave, quantidade) => {
            setCarrinho((atual) => alterarQuantidade(atual, chave, quantidade));
            mudou();
          }}
        />
      </div>

      <aside className="area-lateral">
        <Pagamento
          total={total}
          pagamentos={pagamentos}
          aoAdicionar={(pagamento) => {
            setPagamentos((atual) => [...atual, pagamento]);
            mudou();
          }}
          aoRemover={(indice) => {
            setPagamentos((atual) => atual.filter((_, i) => i !== indice));
            mudou();
          }}
        />

        <section className="painel-cartao">
          {trocoTotal(pagamentos) > 0 && falta === 0 && (
            <p className="troco-destaque text-center">Troco: {formatarCentavos(trocoTotal(pagamentos))}</p>
          )}
          {semEstoque && (
            <div className="alert alert-warning py-2">
              Há item acima do estoque consultado. O servidor confere o saldo atual na finalização.
            </div>
          )}
          {erro.mensagem && (
            <div className="alert alert-danger py-2" role="alert">
              {erro.mensagem}
              {erro.detalhes.length > 0 && (
                <ul className="mb-0 mt-1 small">
                  {erro.detalhes.map((d) => (
                    <li key={d}>{d}</li>
                  ))}
                </ul>
              )}
            </div>
          )}
          <button type="button" className="btn btn-primary btn-lg w-100" disabled={!podeFinalizar} onClick={finalizar}>
            {finalizando ? "Finalizando..." : "Finalizar venda"}
          </button>
          {!podeFinalizar && !finalizando && (
            <p className="form-text text-center mb-0">
              {carrinho.length === 0
                ? "Adicione produtos ao carrinho."
                : falta > 0
                  ? `Lance pagamentos até zerar o valor que falta (${formatarCentavos(falta)}).`
                  : falta < 0
                    ? "Os pagamentos passam do total."
                    : "Lance ao menos um pagamento."}
            </p>
          )}
          {carrinho.length > 0 && (
            <button type="button" className="btn btn-link btn-sm w-100 texto-alerta mt-1" onClick={novaVenda}>
              Descartar venda
            </button>
          )}
        </section>
      </aside>
    </div>
  );
}
