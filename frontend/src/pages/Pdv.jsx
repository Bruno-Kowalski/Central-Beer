import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import api from "../api/client";
import { codigoDeErro, mensagemDeErro } from "../api/erros";
import CampoDinheiro from "../components/CampoDinheiro";
import { Carregando, ErroCarregamento } from "../components/Estado";
import { FORMAS, NOME_FORMA } from "../constantes";
import { useApi } from "../hooks/useApi";
import { useAuth } from "../hooks/useAuth";
import { centavosParaTexto, formatarCentavos, paraCentavos } from "../utils/formatacao";
import {
  DESCONTO_PERCENTUAL,
  DESCONTO_VALOR,
  MODO_CAIXA,
  MODO_UNIDADE,
  adicionarAoCarrinho,
  alterarQuantidade,
  calcularDesconto,
  corpoDaVenda,
  descontoInvalido,
  faltaPagar,
  montarPagamento,
  paraPercentual,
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

/** Atalhos do PDV (teclas de função não conflitam com a digitação nos campos). */
const ATALHOS = [
  { tecla: "F2", acao: "Produto" },
  { tecla: "F3", acao: "Quantidade" },
  { tecla: "F4", acao: "Valor" },
  { tecla: "F6", acao: "Dinheiro" },
  { tecla: "F7", acao: "PIX" },
  { tecla: "F8", acao: "Débito" },
  { tecla: "F9", acao: "Crédito" },
  { tecla: "F10", acao: "Finalizar" },
  { tecla: "Esc", acao: "Limpar busca" },
];
const FORMA_POR_TECLA = { F6: "DINHEIRO", F7: "PIX", F8: "DEBITO", F9: "CREDITO" };

/** Foca (e seleciona o texto de) um campo pelo seletor; devolve se achou. */
function focar(seletor) {
  const elemento = document.querySelector(seletor);
  if (!elemento) return false;
  elemento.focus();
  elemento.select?.();
  return true;
}

async function carregarCaixaAtual() {
  try {
    return (await api.get("/caixas/atual/")).data;
  } catch (erro) {
    if (erro.response?.status === 404) return null;
    throw erro;
  }
}

// --- Busca de produtos ---------------------------------------------------------

function BuscaProdutos({ termo, setTermo, aoAdicionar, ultimaVenda }) {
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
        {buscando ? (
          "Buscando..."
        ) : ultimaVenda ? (
          <span className="texto-sucesso">{ultimaVenda}</span>
        ) : (
          aviso || "Enter adiciona 1 unidade quando houver um único resultado."
        )}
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

function Pagamento({ subtotal, descontoCentavos, total, pagamentos, forma, setForma, aoAdicionar, aoRemover }) {
  const falta = faltaPagar(total, pagamentos);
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
        {descontoCentavos > 0 && (
          <>
            <div className="linha-secundaria">
              <span>Subtotal</span>
              <span>{formatarCentavos(subtotal)}</span>
            </div>
            <div className="linha-secundaria desconto">
              <span>Desconto</span>
              <span>− {formatarCentavos(descontoCentavos)}</span>
            </div>
          </>
        )}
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

// --- Página ---------------------------------------------------------------------------

// --- Desconto (autorizado por administrador) ------------------------------------------------

function Desconto({ subtotal, desconto, bloqueado, aoAplicar, aoRemover }) {
  const { ehAdmin } = useAuth();
  const [aberto, setAberto] = useState(false);
  const [tipo, setTipo] = useState(DESCONTO_VALOR);
  const [valor, setValor] = useState("");
  const [motivo, setMotivo] = useState("");
  const [admin, setAdmin] = useState({ username: "", senha: "" });
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);

  const convertido = tipo === DESCONTO_PERCENTUAL ? paraPercentual(valor) : paraCentavos(valor);
  const previa = convertido ? calcularDesconto(subtotal, { tipo, valor: convertido }) : 0;

  function fechar() {
    setAberto(false);
    setValor("");
    setMotivo("");
    setAdmin({ username: "", senha: "" });
    setErro("");
  }

  async function autorizar(evento) {
    evento.preventDefault();
    if (!convertido || convertido <= 0) {
      setErro(tipo === DESCONTO_PERCENTUAL ? "Informe um percentual entre 0 e 100 (ex.: 10 ou 7,5)." : "Informe um valor válido.");
      return;
    }
    const problema = descontoInvalido(subtotal, { tipo, valor: convertido });
    if (problema) return setErro(problema);
    if (!motivo.trim()) return setErro("Informe o motivo do desconto.");
    if (!ehAdmin && (!admin.username.trim() || !admin.senha)) return setErro("Informe usuário e senha de um administrador.");

    setEnviando(true);
    setErro("");
    try {
      const corpo = { tipo, valor: convertido, motivo: motivo.trim() };
      if (!ehAdmin) Object.assign(corpo, { autorizador_username: admin.username.trim(), autorizador_senha: admin.senha });
      const { data } = await api.post("/vendas/autorizar-desconto/", corpo);
      aoAplicar({ tipo, valor: convertido, motivo: corpo.motivo, autorizacao: data.autorizacao, autorizador: data.autorizador.nome });
      fechar();
    } catch (falha) {
      setErro(mensagemDeErro(falha, "Não foi possível autorizar o desconto."));
      setAdmin((atual) => ({ ...atual, senha: "" })); // senha errada não fica no campo
    } finally {
      setEnviando(false);
    }
  }

  if (desconto) {
    return (
      <section className="painel-cartao desconto-aplicado">
        <div className="d-flex justify-content-between align-items-start gap-2">
          <div className="small">
            <strong>
              Desconto {desconto.tipo === DESCONTO_PERCENTUAL ? `de ${(desconto.valor / 100).toLocaleString("pt-BR")}%` : ""}
            </strong>
            <span className="d-block text-secondary">
              {desconto.motivo} · autorizado por {desconto.autorizador}
            </span>
          </div>
          <button type="button" className="btn btn-sm btn-link texto-alerta p-0" onClick={aoRemover}>
            Remover
          </button>
        </div>
      </section>
    );
  }

  if (!aberto) {
    return (
      <button
        type="button"
        className="btn btn-sm btn-outline-secondary w-100"
        disabled={bloqueado}
        title={bloqueado ? "Remova os pagamentos lançados para dar desconto." : undefined}
        onClick={() => setAberto(true)}
      >
        Desconto (requer administrador)
      </button>
    );
  }

  return (
    <section className="painel-cartao">
      <form onSubmit={autorizar} noValidate autoComplete="off">
        <h3 className="subtitulo mt-0">Desconto na venda</h3>
        <div className="btn-group btn-group-sm w-100 mb-2" role="group" aria-label="Tipo de desconto">
          {[
            [DESCONTO_VALOR, "Em R$"],
            [DESCONTO_PERCENTUAL, "Em %"],
          ].map(([valorTipo, rotulo]) => (
            <button
              key={valorTipo}
              type="button"
              className={`btn ${tipo === valorTipo ? "btn-primary" : "btn-outline-secondary"}`}
              aria-pressed={tipo === valorTipo}
              onClick={() => {
                setTipo(valorTipo);
                setValor("");
                setErro("");
              }}
            >
              {rotulo}
            </button>
          ))}
        </div>
        <div className="mb-2">
          <label htmlFor="desconto-valor" className="form-label">
            {tipo === DESCONTO_PERCENTUAL ? "Percentual" : "Valor"}
          </label>
          <div className="input-group">
            {tipo === DESCONTO_VALOR && <span className="input-group-text">R$</span>}
            <input
              id="desconto-valor"
              className="form-control"
              inputMode="decimal"
              placeholder={tipo === DESCONTO_PERCENTUAL ? "10" : "0,00"}
              value={valor}
              onChange={(e) => setValor(e.target.value)}
              autoFocus
            />
            {tipo === DESCONTO_PERCENTUAL && <span className="input-group-text">%</span>}
          </div>
          {previa > 0 && previa < subtotal && (
            <div className="form-text">
              − {formatarCentavos(previa)} · novo total {formatarCentavos(subtotal - previa)}
            </div>
          )}
        </div>
        <div className="mb-2">
          <label htmlFor="desconto-motivo" className="form-label">
            Motivo
          </label>
          <input
            id="desconto-motivo"
            className="form-control"
            maxLength={255}
            placeholder="Ex.: cliente fiel"
            value={motivo}
            onChange={(e) => setMotivo(e.target.value)}
          />
        </div>
        {!ehAdmin && (
          <div className="campos-lado-a-lado">
            <div className="mb-2">
              <label htmlFor="desconto-admin" className="form-label">
                Usuário do admin
              </label>
              <input
                id="desconto-admin"
                className="form-control"
                autoComplete="off"
                value={admin.username}
                onChange={(e) => setAdmin((atual) => ({ ...atual, username: e.target.value }))}
              />
            </div>
            <div className="mb-2">
              <label htmlFor="desconto-senha" className="form-label">
                Senha do admin
              </label>
              <input
                id="desconto-senha"
                type="password"
                className="form-control"
                autoComplete="new-password"
                value={admin.senha}
                onChange={(e) => setAdmin((atual) => ({ ...atual, senha: e.target.value }))}
              />
            </div>
          </div>
        )}
        {erro && <div className="alert alert-danger py-2 small">{erro}</div>}
        <div className="d-flex gap-2">
          <button type="submit" className="btn btn-sm btn-primary" disabled={enviando}>
            {enviando ? "Autorizando..." : "Autorizar desconto"}
          </button>
          <button type="button" className="btn btn-sm btn-outline-secondary" onClick={fechar} disabled={enviando}>
            Cancelar
          </button>
        </div>
      </form>
    </section>
  );
}

export default function Pdv() {
  const caixa = useApi(carregarCaixaAtual);
  const [carrinho, setCarrinho] = useState([]);
  const [pagamentos, setPagamentos] = useState([]);
  const [finalizando, setFinalizando] = useState(false);
  const [erro, setErro] = useState({ mensagem: "", detalhes: [] });
  const [termo, setTermo] = useState("");
  const [forma, setForma] = useState("PIX");
  // { tipo, valor, motivo, autorizacao, autorizador } — a autorização vem do servidor (senha do admin conferida lá).
  const [desconto, setDesconto] = useState(null);
  // Confirmação curta da venda anterior ("Venda #12 registrada · troco R$ 5,00"); some no próximo produto.
  const [ultimaVenda, setUltimaVenda] = useState("");
  // Um UUID por tentativa de finalização: reenviar a MESMA tentativa (ex.: queda de rede)
  // reaproveita o UUID e o servidor não duplica a venda. Mudou carrinho/pagamento → nova tentativa.
  const operacaoUid = useRef(null);

  const subtotal = totalDoCarrinho(carrinho);
  // Se o carrinho mudar e o desconto deixar de caber (ex.: em R$ maior que o novo subtotal), ele não é aplicado.
  const problemaDesconto = carrinho.length > 0 ? descontoInvalido(subtotal, desconto) : "";
  const descontoCentavos = desconto && !problemaDesconto ? calcularDesconto(subtotal, desconto) : 0;
  const total = subtotal - descontoCentavos;
  const falta = faltaPagar(total, pagamentos);
  const semEstoque = produtosSemEstoque(carrinho).length > 0;
  const podeFinalizar =
    carrinho.length > 0 && pagamentos.length > 0 && falta === 0 && !problemaDesconto && !finalizando;

  function mudou() {
    operacaoUid.current = null;
    setErro({ mensagem: "", detalhes: [] });
  }

  function novaVenda() {
    operacaoUid.current = null;
    setCarrinho([]);
    setPagamentos([]);
    setTermo("");
    setForma("PIX");
    setDesconto(null);
    setErro({ mensagem: "", detalhes: [] });
    focar("#busca-produto");
  }

  async function finalizar() {
    if (!podeFinalizar) return;
    if (!operacaoUid.current) operacaoUid.current = gerarUid();
    setFinalizando(true);
    setErro({ mensagem: "", detalhes: [] });
    try {
      const { data: venda, status } = await api.post("/vendas/", corpoDaVenda(operacaoUid.current, carrinho, pagamentos, desconto));
      // Finalizou, acabou: volta direto para uma venda nova (a NFC-e segue sozinha para a aba Notas fiscais).
      const troco = venda.troco_centavos > 0 ? ` · troco ${formatarCentavos(venda.troco_centavos)}` : "";
      setUltimaVenda(`Venda #${venda.id} ${status === 200 ? "já estava registrada" : "registrada"}${troco}.`);
      novaVenda();
    } catch (falha) {
      const semResposta = !falha.response;
      setErro({
        mensagem: semResposta
          ? `${mensagemDeErro(falha)} Pode finalizar de novo com segurança: a mesma operação não gera venda duplicada.`
          : mensagemDeErro(falha, "Não foi possível finalizar a venda."),
        detalhes: [].concat(falha.response?.data?.erros?.itens || [], falha.response?.data?.erros?.pagamentos || []),
      });
      if (codigoDeErro(falha) === "caixa_nao_aberto") caixa.recarregar();
      // Autorização vencida (15 min) ou recusada: o desconto sai e precisa ser autorizado de novo.
      if (codigoDeErro(falha)?.startsWith("autorizacao_desconto")) setDesconto(null);
    } finally {
      setFinalizando(false);
    }
  }

  // Atalhos de teclado (reinscritos a cada render para usar o estado atual; só mexem em foco e estado).
  useEffect(() => {
    function aoTeclar(evento) {
      const tecla = evento.key === "Escape" ? "Esc" : evento.key;
      if (tecla === "F2") focar("#busca-produto");
      else if (tecla === "F3") focar(".lista-carrinho li:last-child input");
      else if (tecla === "F4") focar("#pag-valor");
      else if (FORMA_POR_TECLA[tecla]) {
        setForma(FORMA_POR_TECLA[tecla]);
        setTimeout(() => focar("#pag-valor"), 0); // depois do render da forma escolhida
      } else if (tecla === "F10") finalizar();
      else if (tecla === "Esc") {
        setTermo("");
        focar("#busca-produto");
      } else return;
      evento.preventDefault(); // impede as ações padrão do navegador (F3 buscar, F10 menu...)
    }
    window.addEventListener("keydown", aoTeclar);
    return () => window.removeEventListener("keydown", aoTeclar);
  });

  // Pagamento quitado: o foco vai para "Finalizar", e um Enter fecha a venda.
  const quitado = carrinho.length > 0 && pagamentos.length > 0 && falta === 0;
  useEffect(() => {
    if (quitado) focar("#btn-finalizar");
  }, [quitado]);

  if (caixa.carregando && caixa.dados === null && !caixa.erro) return <Carregando texto="Verificando o caixa..." />;
  if (caixa.erro && caixa.dados === null) return <ErroCarregamento mensagem={caixa.erro} aoTentarDeNovo={caixa.recarregar} />;
  if (!caixa.dados) {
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

  return (
    <div className="pagina-grade pdv">
      <div className="area-principal">
        <BuscaProdutos
          termo={termo}
          setTermo={setTermo}
          ultimaVenda={ultimaVenda}
          aoAdicionar={(produto, modo) => {
            setCarrinho((atual) => adicionarAoCarrinho(atual, produto, modo));
            setUltimaVenda("");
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
        <p className="atalhos-pdv" aria-label="Atalhos de teclado">
          {ATALHOS.map((a) => (
            <span key={a.tecla}>
              <kbd>{a.tecla}</kbd> {a.acao}
            </span>
          ))}
        </p>
      </div>

      <aside className="area-lateral">
        <Pagamento
          subtotal={subtotal}
          descontoCentavos={descontoCentavos}
          total={total}
          pagamentos={pagamentos}
          forma={forma}
          setForma={setForma}
          aoAdicionar={(pagamento) => {
            setPagamentos((atual) => [...atual, pagamento]);
            mudou();
          }}
          aoRemover={(indice) => {
            setPagamentos((atual) => atual.filter((_, i) => i !== indice));
            mudou();
          }}
        />

        {carrinho.length > 0 && (
          <Desconto
            subtotal={subtotal}
            desconto={desconto}
            bloqueado={pagamentos.length > 0}
            aoAplicar={(novo) => {
              setDesconto(novo);
              mudou();
            }}
            aoRemover={() => {
              setDesconto(null);
              mudou();
            }}
          />
        )}
        {problemaDesconto && <div className="alert alert-warning py-2 small">{problemaDesconto} Remova o desconto.</div>}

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
          <button
            id="btn-finalizar"
            type="button"
            className="btn btn-primary btn-lg w-100"
            disabled={!podeFinalizar}
            onClick={finalizar}
          >
            {finalizando ? "Finalizando..." : "Finalizar venda (F10)"}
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
