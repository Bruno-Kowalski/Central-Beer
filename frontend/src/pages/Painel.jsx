import { Link } from "react-router-dom";

import api from "../api/client";
import { ErroCarregamento } from "../components/Estado";
import { useApi } from "../hooks/useApi";
import { useAuth } from "../hooks/useAuth";
import { modulosVisiveis } from "../rotas";
import { formatarCentavos, formatarDataHora, hojeISO } from "../utils/formatacao";

/** Busca os indicadores em paralelo; cada um falha sozinho sem derrubar os outros. */
async function carregarIndicadores() {
  const hoje = hojeISO();
  const [produtos, vendasHoje, alertas, caixa, notas] = await Promise.allSettled([
    api.get("/produtos/", { params: { ativo: true, page_size: 1 } }),
    api.get("/vendas/", { params: { data_inicio: hoje, data_fim: hoje, status: "FINALIZADA", page_size: 1 } }),
    api.get("/estoque/", { params: { abaixo_minimo: true, ativo: true, page_size: 5, ordering: "estoque_atual_unidades" } }),
    api.get("/caixas/atual/").then(async ({ data }) => ({
      caixa: data,
      resumo: (await api.get(`/caixas/${data.id}/resumo/`)).data,
    })),
    api.get("/notas-fiscais/contagem/"),
  ]);

  const caixaFechado = caixa.status === "rejected" && caixa.reason?.response?.status === 404;
  const valor = (resultado) => (resultado.status === "fulfilled" ? resultado.value : null);
  const falhas = [produtos, vendasHoje, alertas, notas].filter((r) => r.status === "rejected").length +
    (caixa.status === "rejected" && !caixaFechado ? 1 : 0);

  return {
    produtosAtivos: valor(produtos)?.data.count ?? null,
    vendasHoje: valor(vendasHoje)?.data.count ?? null,
    alertas: valor(alertas)?.data ?? null,
    caixa: caixaFechado ? { fechado: true } : valor(caixa),
    notasSemAutorizacao: valor(notas) ? valor(notas).data.pendentes + valor(notas).data.rejeitadas : 0,
    falhas,
  };
}

function Indicador({ numero, titulo, valor, legenda, destaque, link }) {
  const conteudo = (
    <>
      <span className="indicator-number">{numero}</span>
      <h3>{titulo}</h3>
      <strong className={destaque || ""}>{valor ?? "—"}</strong>
      {legenda && <span className="card-caption">{legenda}</span>}
    </>
  );
  return link ? (
    <Link to={link} className="indicator-card indicador-link">
      {conteudo}
    </Link>
  ) : (
    <article className="indicator-card">{conteudo}</article>
  );
}

export default function Painel() {
  const { usuario, ehAdmin } = useAuth();
  const { dados, erro, carregando, recarregar } = useApi(carregarIndicadores);
  const primeiroNome = usuario.nome.split(" ")[0];
  const caixa = dados?.caixa;
  const alertas = dados?.alertas;

  return (
    <>
      <section className="welcome-section">
        <div>
          <span className="eyebrow">VISÃO GERAL</span>
          <h1>Olá, {primeiroNome}.</h1>
          <p>Centralize a gestão de produtos, estoque, vendas e caixa em um único lugar.</p>
        </div>
        <div className="welcome-symbol">CB</div>
      </section>

      <section className="section-block">
        <div className="section-heading d-flex flex-wrap justify-content-between align-items-end gap-2">
          <div>
            <h2>Indicadores</h2>
            <p>Situação da loja agora.</p>
          </div>
          <button type="button" className="btn btn-sm btn-outline-secondary" onClick={recarregar} disabled={carregando}>
            {carregando ? "Atualizando..." : "Atualizar"}
          </button>
        </div>

        {erro && <ErroCarregamento mensagem={erro} aoTentarDeNovo={recarregar} />}
        {dados?.notasSemAutorizacao > 0 && (
          <div className="alert alert-warning py-2 d-flex flex-wrap justify-content-between align-items-center gap-2">
            <span>
              {dados.notasSemAutorizacao} NFC-e ainda não autorizada(s) pela SEFAZ (pendentes ou rejeitadas).
            </span>
            <Link to="/notas-fiscais" className="btn btn-sm btn-outline-light">
              Ver notas fiscais
            </Link>
          </div>
        )}
        {dados?.falhas > 0 && (
          <div className="alert alert-warning py-2">Alguns indicadores não puderam ser carregados.</div>
        )}

        <div className="indicator-grid indicadores-4">
          <Indicador
            numero="01"
            titulo="Caixa"
            link="/caixa"
            valor={carregando && !dados ? "..." : caixa?.fechado ? "Fechado" : caixa ? "Aberto" : "—"}
            destaque={caixa?.fechado ? "texto-alerta" : caixa ? "texto-sucesso" : ""}
            legenda={
              caixa?.caixa
                ? `Desde ${formatarDataHora(caixa.caixa.aberto_em)} · ${caixa.caixa.operador_abertura.nome}`
                : caixa?.fechado
                  ? "Abra o caixa para começar a vender"
                  : null
            }
          />
          <Indicador
            numero="02"
            titulo="Vendas no caixa atual"
            link="/vendas"
            valor={caixa?.resumo ? formatarCentavos(caixa.resumo.vendas.total_centavos) : caixa?.fechado ? "—" : null}
            legenda={caixa?.resumo ? `${caixa.resumo.vendas.quantidade} venda(s) finalizada(s)` : null}
          />
          <Indicador
            numero="03"
            titulo="Vendas hoje"
            link="/vendas"
            valor={dados?.vendasHoje}
            legenda="Vendas finalizadas no dia"
          />
          <Indicador
            numero="04"
            titulo="Estoque baixo"
            link="/estoque"
            valor={alertas?.count}
            destaque={alertas?.count ? "texto-alerta" : "texto-sucesso"}
            legenda={dados ? `de ${dados.produtosAtivos ?? "—"} produtos ativos` : null}
          />
        </div>

        {alertas?.results?.length > 0 && (
          <div className="painel-alertas">
            <h3>Produtos no estoque mínimo ou abaixo</h3>
            <ul>
              {alertas.results.map((produto) => (
                <li key={produto.produto_id}>
                  <span>
                    <strong>{produto.nome}</strong> <small>{produto.codigo_interno}</small>
                  </span>
                  <span className="texto-alerta">
                    {produto.estoque_atual_unidades} / mín. {produto.estoque_minimo_unidades} un.
                  </span>
                </li>
              ))}
            </ul>
            {alertas.count > alertas.results.length && (
              <Link to="/estoque" className="small">
                Ver todos os {alertas.count} produtos
              </Link>
            )}
          </div>
        )}
      </section>

      <section className="section-block">
        <div className="section-heading">
          <h2>Módulos do sistema</h2>
          <p>Acesse as áreas disponíveis para o seu perfil.</p>
        </div>
        <div className="module-grid">
          {modulosVisiveis(ehAdmin).map((modulo) => (
            <Link to={modulo.caminho} className="module-card" key={modulo.caminho}>
              <div className="module-card-header">
                <span className="module-code">{modulo.codigo}</span>
                {modulo.somenteAdmin && <span className="planned-tag">ADMINISTRADOR</span>}
              </div>
              <h3>{modulo.nome}</h3>
              <p>{modulo.descricao}</p>
            </Link>
          ))}
        </div>
      </section>
    </>
  );
}
