import { useState } from "react";
import { Link } from "react-router-dom";

import api from "../api/client";
import { errosDeCampo, mensagemDeErro } from "../api/erros";
import CampoDinheiro from "../components/CampoDinheiro";
import { Carregando, ErroCarregamento, Vazio } from "../components/Estado";
import { FORMAS, NOME_FORMA } from "../constantes";
import { useApi } from "../hooks/useApi";
import { formatarCentavos, formatarDataHora } from "../utils/formatacao";


/** Caixa aberto + resumo + movimentações, ou { caixa: null } se não houver caixa aberto. */
async function carregarCaixa() {
  try {
    const { data: caixa } = await api.get("/caixas/atual/");
    const [resumo, movimentacoes] = await Promise.all([
      api.get(`/caixas/${caixa.id}/resumo/`),
      api.get(`/caixas/${caixa.id}/movimentacoes/`),
    ]);
    return { caixa, resumo: resumo.data, movimentacoes: movimentacoes.data };
  } catch (erro) {
    if (erro.response?.status === 404) return { caixa: null };
    throw erro;
  }
}

// --- Abertura -----------------------------------------------------------------

function AbrirCaixa({ aoAbrir }) {
  const [valor, setValor] = useState({ texto: "", centavos: null });
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState("");

  async function abrir(evento) {
    evento.preventDefault();
    const centavos = valor.texto.trim() === "" ? 0 : valor.centavos;
    if (centavos === null || centavos < 0) {
      setErro("Informe um valor inicial válido (pode ser 0,00).");
      return;
    }
    setEnviando(true);
    setErro("");
    try {
      await api.post("/caixas/abrir/", { valor_inicial_centavos: centavos });
      aoAbrir();
    } catch (falha) {
      setErro(mensagemDeErro(falha));
      if (falha.response?.status === 409) aoAbrir(); // outro usuário abriu antes: recarrega
    } finally {
      setEnviando(false);
    }
  }

  return (
    <section className="painel-cartao painel-destaque">
      <span className="eyebrow">CAIXA FECHADO</span>
      <h2>Abrir o caixa</h2>
      <p className="text-secondary small">
        Informe o fundo de troco em dinheiro. Só pode haver um caixa aberto por vez na loja.
      </p>
      <form onSubmit={abrir} className="formulario-linha" noValidate>
        <div>
          <label htmlFor="valor-inicial" className="form-label">
            Valor inicial (fundo de troco)
          </label>
          <CampoDinheiro id="valor-inicial" texto={valor.texto} aoMudar={setValor} invalido={Boolean(erro)} autoFocus />
        </div>
        <button type="submit" className="btn btn-primary" disabled={enviando}>
          {enviando ? "Abrindo..." : "Abrir caixa"}
        </button>
      </form>
      {erro && <div className="alert alert-danger py-2 mt-3 mb-0">{erro}</div>}
    </section>
  );
}

// --- Retirada / reforço -----------------------------------------------------------

function Movimentar({ caixaId, dinheiroEsperado, aoMovimentar }) {
  const [tipo, setTipo] = useState("RETIRADA");
  const [valor, setValor] = useState({ texto: "", centavos: null });
  const [motivo, setMotivo] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState("");
  const [erros, setErros] = useState({});
  const [sucesso, setSucesso] = useState("");

  async function registrar(evento) {
    evento.preventDefault();
    const novosErros = {};
    if (!valor.centavos || valor.centavos <= 0) novosErros.valor_centavos = "Informe um valor maior que zero.";
    if (!motivo.trim()) novosErros.motivo = "Informe o motivo.";
    setErros(novosErros);
    setSucesso("");
    if (Object.keys(novosErros).length) return;

    setEnviando(true);
    setErro("");
    try {
      await api.post(`/caixas/${caixaId}/movimentacoes/`, {
        tipo,
        valor_centavos: valor.centavos,
        motivo: motivo.trim(),
      });
      setSucesso(`${tipo === "RETIRADA" ? "Retirada" : "Reforço"} de ${formatarCentavos(valor.centavos)} registrado.`);
      setValor({ texto: "", centavos: null });
      setMotivo("");
      aoMovimentar();
    } catch (falha) {
      setErro(mensagemDeErro(falha));
      setErros(errosDeCampo(falha));
    } finally {
      setEnviando(false);
    }
  }

  return (
    <form onSubmit={registrar} noValidate>
      <div className="btn-group w-100 mb-3" role="group" aria-label="Tipo de movimentação">
        {[
          ["RETIRADA", "Retirada (sangria)"],
          ["REFORCO", "Reforço"],
        ].map(([valorTipo, rotulo]) => (
          <button
            key={valorTipo}
            type="button"
            className={`btn ${tipo === valorTipo ? "btn-primary" : "btn-outline-secondary"}`}
            onClick={() => setTipo(valorTipo)}
            aria-pressed={tipo === valorTipo}
          >
            {rotulo}
          </button>
        ))}
      </div>
      <div className="mb-3">
        <label htmlFor="mov-valor" className="form-label">
          Valor
        </label>
        <CampoDinheiro id="mov-valor" texto={valor.texto} aoMudar={setValor} invalido={Boolean(erros.valor_centavos)} />
        {erros.valor_centavos && <div className="text-danger small mt-1">{erros.valor_centavos}</div>}
        {tipo === "RETIRADA" && (
          <div className="form-text">Dinheiro disponível no caixa: {formatarCentavos(dinheiroEsperado)}</div>
        )}
      </div>
      <div className="mb-3">
        <label htmlFor="mov-motivo" className="form-label">
          Motivo
        </label>
        <input
          id="mov-motivo"
          className={`form-control ${erros.motivo ? "is-invalid" : ""}`}
          maxLength={255}
          placeholder={tipo === "RETIRADA" ? "Ex.: depósito no cofre" : "Ex.: troco extra"}
          value={motivo}
          onChange={(e) => setMotivo(e.target.value)}
        />
        {erros.motivo && <div className="invalid-feedback">{erros.motivo}</div>}
      </div>
      <button type="submit" className="btn btn-outline-warning w-100" disabled={enviando}>
        {enviando ? "Registrando..." : `Registrar ${tipo === "RETIRADA" ? "retirada" : "reforço"}`}
      </button>
      {erro && <div className="alert alert-danger py-2 mt-3 mb-0">{erro}</div>}
      {sucesso && <div className="alert alert-success py-2 mt-3 mb-0">{sucesso}</div>}
    </form>
  );
}

// --- Fechamento ---------------------------------------------------------------------

function FecharCaixa({ caixaId, esperado, aoFechar }) {
  const [conferidos, setConferidos] = useState(() =>
    Object.fromEntries(FORMAS.map((f) => [f.valor, { texto: "", centavos: null }])),
  );
  const [confirmando, setConfirmando] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState("");

  const valores = FORMAS.map((forma) => {
    const campo = conferidos[forma.valor];
    const vazio = campo.texto.trim() === "";
    const conferido = vazio ? 0 : campo.centavos;
    return { ...forma, campo, conferido, invalido: !vazio && (campo.centavos === null || campo.centavos < 0) };
  });
  const algumInvalido = valores.some((v) => v.invalido);

  async function fechar() {
    setEnviando(true);
    setErro("");
    try {
      const { data } = await api.post(`/caixas/${caixaId}/fechar/`, {
        conferencias: valores.map((v) => ({ forma_pagamento: v.valor, valor_conferido_centavos: v.conferido })),
      });
      aoFechar(data);
    } catch (falha) {
      setErro(mensagemDeErro(falha));
      setConfirmando(false);
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div>
      <p className="text-secondary small">
        Conte o que há no caixa e informe o valor de cada forma de pagamento. Campo em branco conta como zero.
      </p>
      <div className="table-responsive">
        <table className="table tabela-escura align-middle">
          <thead>
            <tr>
              <th>Forma</th>
              <th className="text-end">Esperado</th>
              <th style={{ minWidth: 150 }}>Conferido</th>
              <th className="text-end">Diferença</th>
            </tr>
          </thead>
          <tbody>
            {valores.map((v) => {
              const diferenca = v.invalido ? null : v.conferido - esperado[v.valor];
              return (
                <tr key={v.valor}>
                  <td>{v.nome}</td>
                  <td className="text-end">{formatarCentavos(esperado[v.valor])}</td>
                  <td>
                    <CampoDinheiro
                      id={`conferido-${v.valor}`}
                      texto={v.campo.texto}
                      invalido={v.invalido}
                      aoMudar={(novo) => {
                        setConferidos((atual) => ({ ...atual, [v.valor]: novo }));
                        setConfirmando(false);
                      }}
                      aria-label={`Valor conferido em ${v.nome}`}
                    />
                  </td>
                  <td className={`text-end ${diferenca < 0 ? "texto-alerta" : diferenca > 0 ? "texto-sucesso" : ""}`}>
                    {diferenca === null ? "—" : formatarCentavos(diferenca)}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {!confirmando ? (
        <button
          type="button"
          className="btn btn-primary"
          disabled={algumInvalido}
          onClick={() => setConfirmando(true)}
        >
          Fechar caixa
        </button>
      ) : (
        <div className="alert alert-warning d-flex flex-wrap align-items-center justify-content-between gap-2 mb-0">
          <span>Confirma o fechamento? Depois de fechado, o caixa não aceita vendas nem cancelamentos.</span>
          <span className="d-flex gap-2">
            <button type="button" className="btn btn-sm btn-outline-light" onClick={() => setConfirmando(false)}>
              Voltar
            </button>
            <button type="button" className="btn btn-sm btn-primary" onClick={fechar} disabled={enviando}>
              {enviando ? "Fechando..." : "Confirmar fechamento"}
            </button>
          </span>
        </div>
      )}
      {erro && <div className="alert alert-danger py-2 mt-3 mb-0">{erro}</div>}
    </div>
  );
}

// --- Resultado do fechamento -----------------------------------------------------------

function ResultadoFechamento({ resumo, aoContinuar }) {
  const conferencias = resumo.caixa.conferencias;
  const total = conferencias.reduce((soma, c) => soma + c.diferenca_centavos, 0);
  return (
    <section className="painel-cartao painel-destaque">
      <span className="eyebrow">CAIXA #{resumo.caixa.id} FECHADO</span>
      <h2>Fechamento concluído</h2>
      <p className="text-secondary small">
        Fechado em {formatarDataHora(resumo.caixa.fechado_em)} por {resumo.caixa.operador_fechamento?.nome}.
      </p>
      <div className="table-responsive">
        <table className="table tabela-escura">
          <thead>
            <tr>
              <th>Forma</th>
              <th className="text-end">Esperado</th>
              <th className="text-end">Conferido</th>
              <th className="text-end">Diferença</th>
            </tr>
          </thead>
          <tbody>
            {conferencias.map((c) => (
              <tr key={c.forma_pagamento}>
                <td>{NOME_FORMA[c.forma_pagamento]}</td>
                <td className="text-end">{formatarCentavos(c.valor_esperado_centavos)}</td>
                <td className="text-end">{formatarCentavos(c.valor_conferido_centavos)}</td>
                <td className={`text-end ${c.diferenca_centavos < 0 ? "texto-alerta" : c.diferenca_centavos > 0 ? "texto-sucesso" : ""}`}>
                  {formatarCentavos(c.diferenca_centavos)}
                </td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <th colSpan={3}>Diferença total</th>
              <th className={`text-end ${total < 0 ? "texto-alerta" : total > 0 ? "texto-sucesso" : ""}`}>
                {formatarCentavos(total)}
              </th>
            </tr>
          </tfoot>
        </table>
      </div>
      <p className="small text-secondary">Diferença negativa = falta; positiva = sobra.</p>
      <button type="button" className="btn btn-primary" onClick={aoContinuar}>
        Continuar
      </button>
    </section>
  );
}

// --- Página ------------------------------------------------------------------------------

function Valor({ rotulo, valor, destaque }) {
  return (
    <div className="valor-resumo">
      <span>{rotulo}</span>
      <strong className={destaque || ""}>{valor}</strong>
    </div>
  );
}

export default function Caixa() {
  const { dados, erro, carregando, recarregar } = useApi(carregarCaixa);
  const [fechamento, setFechamento] = useState(null);

  if (fechamento) {
    return (
      <ResultadoFechamento
        resumo={fechamento}
        aoContinuar={() => {
          setFechamento(null);
          recarregar();
        }}
      />
    );
  }
  if (carregando && !dados) return <Carregando texto="Carregando o caixa..." />;
  if (erro && !dados) return <ErroCarregamento mensagem={erro} aoTentarDeNovo={recarregar} />;
  if (!dados.caixa) return <AbrirCaixa aoAbrir={recarregar} />;

  const { caixa, resumo, movimentacoes } = dados;

  return (
    <div className="pagina-grade">
      <section className="painel-cartao area-principal">
        <div className="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-3">
          <div>
            <span className="eyebrow">CAIXA #{caixa.id} ABERTO</span>
            <h2>Resumo do caixa</h2>
            <p className="text-secondary small mb-0">
              Aberto em {formatarDataHora(caixa.aberto_em)} por {caixa.operador_abertura.nome}
            </p>
          </div>
          <div className="d-flex gap-2">
            <Link to="/pdv" className="btn btn-primary btn-sm">
              Ir para o PDV
            </Link>
            <button type="button" className="btn btn-outline-secondary btn-sm" onClick={recarregar} disabled={carregando}>
              {carregando ? "Atualizando..." : "Atualizar"}
            </button>
          </div>
        </div>
        {erro && <ErroCarregamento mensagem={erro} aoTentarDeNovo={recarregar} />}

        <div className="grade-valores">
          <Valor rotulo="Valor inicial" valor={formatarCentavos(resumo.valor_inicial_centavos)} />
          <Valor
            rotulo={`Vendas (${resumo.vendas.quantidade})`}
            valor={formatarCentavos(resumo.vendas.total_centavos)}
            destaque="texto-sucesso"
          />
          <Valor rotulo="Reforços" valor={formatarCentavos(resumo.reforcos_centavos)} />
          <Valor rotulo="Retiradas" valor={formatarCentavos(resumo.retiradas_centavos)} />
          <Valor
            rotulo={`Cancelamentos (${resumo.cancelamentos.quantidade})`}
            valor={formatarCentavos(resumo.cancelamentos.total_centavos)}
            destaque={resumo.cancelamentos.quantidade ? "texto-alerta" : ""}
          />
          <Valor
            rotulo="Dinheiro esperado"
            valor={formatarCentavos(resumo.esperado_por_forma.DINHEIRO)}
            destaque="texto-marca"
          />
        </div>

        <h3 className="subtitulo">Vendas por forma de pagamento</h3>
        <div className="grade-valores">
          {FORMAS.map((f) => (
            <Valor key={f.valor} rotulo={f.nome} valor={formatarCentavos(resumo.vendas.por_forma[f.valor])} />
          ))}
        </div>

        <h3 className="subtitulo">Fechar o caixa</h3>
        <FecharCaixa caixaId={caixa.id} esperado={resumo.esperado_por_forma} aoFechar={setFechamento} />
      </section>

      <aside className="area-lateral">
        <section className="painel-cartao">
          <h3 className="subtitulo mt-0">Retirada ou reforço</h3>
          <Movimentar caixaId={caixa.id} dinheiroEsperado={resumo.esperado_por_forma.DINHEIRO} aoMovimentar={recarregar} />
        </section>

        <section className="painel-cartao">
          <h3 className="subtitulo mt-0">Movimentações</h3>
          {movimentacoes.length === 0 ? (
            <Vazio>Nenhuma retirada ou reforço neste caixa.</Vazio>
          ) : (
            <ul className="lista-simples">
              {movimentacoes.map((m) => (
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
        </section>
      </aside>
    </div>
  );
}
