import { useCallback, useState } from "react";

import { listarCategorias } from "../api/catalogo";
import api from "../api/client";
import { errosDeCampo, mensagemDeErro } from "../api/erros";
import CampoDinheiro from "../components/CampoDinheiro";
import { Carregando, ErroCarregamento, Vazio } from "../components/Estado";
import Paginacao from "../components/Paginacao";
import { OPCOES_ATIVO } from "../constantes";
import { useApi } from "../hooks/useApi";
import { useAuth } from "../hooks/useAuth";
import { useValorAtrasado } from "../hooks/useValorAtrasado";
import { centavosParaTexto, formatarCentavos } from "../utils/formatacao";
import { inteiroOuNulo, semVazios } from "../utils/parametros";

const PRODUTO_VAZIO = {
  categoria: "",
  codigo_interno: "",
  codigo_barras: "",
  nome: "",
  marca: "",
  apresentacao: "",
  ncm: "",
  preco: { texto: "", centavos: null },
  unidades_por_caixa: "1",
  estoque_minimo_unidades: "0",
  ativo: true,
};

function paraFormulario(produto) {
  return {
    categoria: String(produto.categoria),
    codigo_interno: produto.codigo_interno,
    codigo_barras: produto.codigo_barras ?? "",
    nome: produto.nome,
    marca: produto.marca ?? "",
    apresentacao: produto.apresentacao ?? "",
    ncm: produto.ncm ?? "",
    preco: { texto: centavosParaTexto(produto.preco_unitario_centavos), centavos: produto.preco_unitario_centavos },
    unidades_por_caixa: String(produto.unidades_por_caixa),
    estoque_minimo_unidades: String(produto.estoque_minimo_unidades),
    ativo: produto.ativo,
  };
}

/** Valida no front o que dá para validar (o servidor confere tudo de novo). */
function validarProduto(campos) {
  const erros = {};
  if (!campos.categoria) erros.categoria = "Escolha a categoria.";
  if (!campos.codigo_interno.trim()) erros.codigo_interno = "Informe o código interno.";
  if (!campos.nome.trim()) erros.nome = "Informe o nome do produto.";
  if (campos.preco.centavos === null || campos.preco.centavos < 0) erros.preco_unitario_centavos = "Informe um preço válido.";
  if (inteiroOuNulo(campos.unidades_por_caixa, 1) === null) erros.unidades_por_caixa = "Use um número inteiro maior que zero.";
  if (inteiroOuNulo(campos.estoque_minimo_unidades, 0) === null) erros.estoque_minimo_unidades = "Use um número inteiro (0 ou mais).";
  const ncm = campos.ncm.replace(/\D/g, "");
  if (campos.ncm.trim() && ncm.length !== 8) erros.ncm = "O NCM tem 8 dígitos (ex.: 2203.00.00).";
  return erros;
}

// --- Formulário de produto ------------------------------------------------------

function FormProduto({ produto, categorias, aoSalvar, aoCancelar }) {
  const novo = !produto;
  const [campos, setCampos] = useState(() => (novo ? PRODUTO_VAZIO : paraFormulario(produto)));
  const [erros, setErros] = useState({});
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [confirmandoExclusao, setConfirmandoExclusao] = useState(false);

  const alterar = (campo) => (evento) => {
    const valor = evento.target.type === "checkbox" ? evento.target.checked : evento.target.value;
    setCampos((atual) => ({ ...atual, [campo]: valor }));
  };

  // Categoria inativa só aparece se já for a do produto (o servidor permite manter).
  const opcoesCategoria = categorias.filter((c) => c.ativo || String(c.id) === campos.categoria);

  async function salvar(evento) {
    evento.preventDefault();
    const encontrados = validarProduto(campos);
    setErros(encontrados);
    setErro("");
    if (Object.keys(encontrados).length) return;

    const corpo = {
      categoria: Number(campos.categoria),
      codigo_interno: campos.codigo_interno.trim(),
      codigo_barras: campos.codigo_barras.trim() || null,
      nome: campos.nome.trim(),
      marca: campos.marca.trim(),
      apresentacao: campos.apresentacao.trim(),
      ncm: campos.ncm.replace(/\D/g, ""),
      preco_unitario_centavos: campos.preco.centavos,
      unidades_por_caixa: Number(campos.unidades_por_caixa),
      estoque_minimo_unidades: Number(campos.estoque_minimo_unidades),
      ativo: campos.ativo,
    };
    setEnviando(true);
    try {
      const { data } = novo ? await api.post("/produtos/", corpo) : await api.patch(`/produtos/${produto.id}/`, corpo);
      aoSalvar(data, novo ? "Produto cadastrado." : "Produto atualizado.");
    } catch (falha) {
      setErro(mensagemDeErro(falha));
      setErros(errosDeCampo(falha));
    } finally {
      setEnviando(false);
    }
  }

  async function excluir() {
    setEnviando(true);
    setErro("");
    try {
      await api.delete(`/produtos/${produto.id}/`);
      aoSalvar(null, "Produto excluído.");
    } catch (falha) {
      setErro(mensagemDeErro(falha));
      setConfirmandoExclusao(false);
    } finally {
      setEnviando(false);
    }
  }

  const campoTexto = (campo, rotulo, props = {}) => (
    <div className="mb-3">
      <label htmlFor={`produto-${campo}`} className="form-label">
        {rotulo}
      </label>
      <input
        id={`produto-${campo}`}
        className={`form-control ${erros[campo] ? "is-invalid" : ""}`}
        value={campos[campo]}
        onChange={alterar(campo)}
        autoComplete="off"
        {...props}
      />
      {erros[campo] && <div className="invalid-feedback">{erros[campo]}</div>}
    </div>
  );

  return (
    <form onSubmit={salvar} noValidate>
      <h3 className="subtitulo mt-0">{novo ? "Novo produto" : `Editar: ${produto.nome}`}</h3>

      <div className="mb-3">
        <label htmlFor="produto-categoria" className="form-label">
          Categoria
        </label>
        <select
          id="produto-categoria"
          className={`form-select ${erros.categoria ? "is-invalid" : ""}`}
          value={campos.categoria}
          onChange={alterar("categoria")}
        >
          <option value="">Escolha...</option>
          {opcoesCategoria.map((c) => (
            <option key={c.id} value={c.id}>
              {c.nome}
              {c.ativo ? "" : " (inativa)"}
            </option>
          ))}
        </select>
        {erros.categoria && <div className="invalid-feedback">{erros.categoria}</div>}
      </div>
      {campoTexto("nome", "Nome", { maxLength: 150, autoFocus: novo })}
      <div className="campos-lado-a-lado">
        {campoTexto("codigo_interno", "Código interno", { maxLength: 40 })}
        {campoTexto("codigo_barras", "Código de barras (opcional)", { maxLength: 32, inputMode: "numeric" })}
      </div>
      <div className="campos-lado-a-lado">
        {campoTexto("marca", "Marca (opcional)", { maxLength: 100 })}
        {campoTexto("apresentacao", "Apresentação (opcional)", { maxLength: 100, placeholder: "Ex.: lata 350 ml" })}
      </div>
      {campoTexto("ncm", "NCM (necessário para emitir NFC-e)", {
        maxLength: 10,
        inputMode: "numeric",
        placeholder: "Ex.: 2203.00.00",
      })}
      <div className="mb-3">
        <label htmlFor="produto-preco" className="form-label">
          Preço por unidade
        </label>
        <CampoDinheiro
          id="produto-preco"
          texto={campos.preco.texto}
          aoMudar={(preco) => setCampos((atual) => ({ ...atual, preco }))}
          invalido={Boolean(erros.preco_unitario_centavos)}
        />
        {erros.preco_unitario_centavos && <div className="text-danger small mt-1">{erros.preco_unitario_centavos}</div>}
      </div>
      <div className="campos-lado-a-lado">
        {campoTexto("unidades_por_caixa", "Unidades por caixa", { inputMode: "numeric" })}
        {campoTexto("estoque_minimo_unidades", "Estoque mínimo (un.)", { inputMode: "numeric" })}
      </div>
      {!novo && (
        <p className="form-text mt-0">
          Estoque atual: <strong>{produto.estoque_atual_unidades} un.</strong> — o saldo só muda por entradas, ajustes e
          vendas (tela Estoque).
        </p>
      )}
      <div className="form-check form-switch mb-3">
        <input
          id="produto-ativo"
          className="form-check-input"
          type="checkbox"
          role="switch"
          checked={campos.ativo}
          onChange={alterar("ativo")}
        />
        <label htmlFor="produto-ativo" className="form-check-label">
          Ativo (aparece no PDV)
        </label>
      </div>

      <div className="d-flex flex-wrap gap-2">
        <button type="submit" className="btn btn-primary" disabled={enviando}>
          {enviando ? "Salvando..." : "Salvar"}
        </button>
        <button type="button" className="btn btn-outline-secondary" onClick={aoCancelar} disabled={enviando}>
          Cancelar
        </button>
        {!novo && !confirmandoExclusao && (
          <button
            type="button"
            className="btn btn-outline-danger ms-auto"
            onClick={() => setConfirmandoExclusao(true)}
            disabled={enviando}
          >
            Excluir
          </button>
        )}
      </div>
      {confirmandoExclusao && (
        <div className="alert alert-warning mt-3 mb-0">
          <p className="mb-2">
            Excluir <strong>{produto.nome}</strong>? Só é possível se o produto nunca teve vendas nem movimentações; caso
            contrário, inative-o.
          </p>
          <span className="d-flex gap-2">
            <button type="button" className="btn btn-sm btn-outline-light" onClick={() => setConfirmandoExclusao(false)}>
              Voltar
            </button>
            <button type="button" className="btn btn-sm btn-danger" onClick={excluir} disabled={enviando}>
              Confirmar exclusão
            </button>
          </span>
        </div>
      )}
      {erro && <div className="alert alert-danger py-2 mt-3 mb-0">{erro}</div>}
    </form>
  );
}

// --- Categorias (admin) ------------------------------------------------------------

function Categorias({ categorias, aoAlterar }) {
  const [editando, setEditando] = useState(null); // null = nova
  const [nome, setNome] = useState("");
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);

  function editar(categoria) {
    setEditando(categoria);
    setNome(categoria ? categoria.nome : "");
    setErro("");
  }

  async function executar(acao) {
    setEnviando(true);
    setErro("");
    try {
      await acao();
      editar(null);
      aoAlterar();
    } catch (falha) {
      setErro(errosDeCampo(falha).nome || mensagemDeErro(falha));
    } finally {
      setEnviando(false);
    }
  }

  function salvar(evento) {
    evento.preventDefault();
    if (!nome.trim()) {
      setErro("Informe o nome da categoria.");
      return;
    }
    executar(() =>
      editando
        ? api.patch(`/categorias/${editando.id}/`, { nome: nome.trim() })
        : api.post("/categorias/", { nome: nome.trim(), ativo: true }),
    );
  }

  return (
    <section className="painel-cartao">
      <h3 className="subtitulo mt-0">Categorias</h3>
      <form onSubmit={salvar} className="d-flex gap-2 mb-2" noValidate>
        <input
          className={`form-control form-control-sm ${erro ? "is-invalid" : ""}`}
          placeholder={editando ? "Novo nome" : "Nova categoria"}
          aria-label={editando ? `Novo nome para ${editando.nome}` : "Nome da nova categoria"}
          maxLength={80}
          value={nome}
          onChange={(e) => setNome(e.target.value)}
        />
        <button type="submit" className="btn btn-sm btn-primary text-nowrap" disabled={enviando}>
          {editando ? "Renomear" : "Adicionar"}
        </button>
        {editando && (
          <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => editar(null)}>
            Cancelar
          </button>
        )}
      </form>
      {erro && <div className="text-danger small mb-2">{erro}</div>}
      {categorias.length === 0 ? (
        <Vazio>Nenhuma categoria cadastrada.</Vazio>
      ) : (
        <ul className="lista-simples">
          {categorias.map((c) => (
            <li key={c.id}>
              <div>
                <strong className={c.ativo ? "" : "text-secondary"}>{c.nome}</strong>
                {!c.ativo && <span>Inativa</span>}
              </div>
              <span className="d-flex gap-1">
                <button type="button" className="btn btn-sm btn-link p-0 px-1" onClick={() => editar(c)}>
                  Editar
                </button>
                <button
                  type="button"
                  className="btn btn-sm btn-link p-0 px-1"
                  disabled={enviando}
                  onClick={() => executar(() => api.patch(`/categorias/${c.id}/`, { ativo: !c.ativo }))}
                >
                  {c.ativo ? "Inativar" : "Reativar"}
                </button>
                <button
                  type="button"
                  className="btn btn-sm btn-link link-danger p-0 px-1"
                  disabled={enviando}
                  onClick={() => executar(() => api.delete(`/categorias/${c.id}/`))}
                  title="Só exclui categorias sem produtos"
                >
                  Excluir
                </button>
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

// --- Página ----------------------------------------------------------------------------

export default function Produtos() {
  const { ehAdmin } = useAuth();
  const [busca, setBusca] = useState("");
  const [filtros, setFiltros] = useState({ categoria: "", ativo: "true", abaixo_minimo: "" });
  const [pagina, setPagina] = useState(1);
  const [formulario, setFormulario] = useState(null); // null | { produto: null (novo) | produto }
  const [aviso, setAviso] = useState("");
  const buscaAtrasada = useValorAtrasado(busca.trim());

  const categorias = useApi(listarCategorias);
  const carregarProdutos = useCallback(
    (signal) =>
      api
        .get("/produtos/", { params: semVazios({ ...filtros, busca: buscaAtrasada, page: pagina }), signal })
        .then((r) => r.data),
    [filtros, buscaAtrasada, pagina],
  );
  const produtos = useApi(carregarProdutos);

  const filtrar = (campo) => (evento) => {
    const valor = evento.target.type === "checkbox" ? (evento.target.checked ? "true" : "") : evento.target.value;
    setFiltros((atual) => ({ ...atual, [campo]: valor }));
    setPagina(1);
  };

  function aoSalvar(_produto, mensagem) {
    setFormulario(null);
    setAviso(mensagem);
    produtos.recarregar();
  }

  const lista = produtos.dados;

  return (
    <div className="pagina-grade">
      <section className="painel-cartao area-principal">
        <div className="cabecalho-pagina">
          <div>
            <span className="eyebrow">CATÁLOGO</span>
            <h2>Produtos</h2>
          </div>
          {ehAdmin && (
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => {
                setFormulario({ produto: null });
                setAviso("");
              }}
            >
              Novo produto
            </button>
          )}
        </div>

        <div className="barra-filtros">
          <input
            type="search"
            className="form-control"
            placeholder="Nome, marca ou código"
            aria-label="Buscar produtos"
            value={busca}
            onChange={(e) => {
              setBusca(e.target.value);
              setPagina(1);
            }}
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
              id="filtro-abaixo-minimo"
              className="form-check-input"
              type="checkbox"
              checked={filtros.abaixo_minimo === "true"}
              onChange={filtrar("abaixo_minimo")}
            />
            <label htmlFor="filtro-abaixo-minimo" className="form-check-label">
              Estoque baixo
            </label>
          </div>
        </div>

        {aviso && <div className="alert alert-success py-2">{aviso}</div>}
        {produtos.erro && <ErroCarregamento mensagem={produtos.erro} aoTentarDeNovo={produtos.recarregar} />}
        {!lista && produtos.carregando && <Carregando texto="Carregando produtos..." />}
        {lista && lista.results.length === 0 && <Vazio>Nenhum produto encontrado com esses filtros.</Vazio>}
        {lista && lista.results.length > 0 && (
          <div className={`table-responsive ${produtos.carregando ? "carregando-sobre" : ""}`}>
            <table className="table tabela-escura align-middle">
              <thead>
                <tr>
                  <th>Produto</th>
                  <th>Categoria</th>
                  <th className="text-end">Preço</th>
                  <th className="text-end">Estoque</th>
                  {ehAdmin && <th aria-label="Ações" />}
                </tr>
              </thead>
              <tbody>
                {lista.results.map((p) => (
                  <tr key={p.id} className={p.ativo ? "" : "linha-inativa"}>
                    <td>
                      <strong>{p.nome}</strong>
                      {!p.ativo && <span className="badge text-bg-secondary ms-2">Inativo</span>}
                      <small className="d-block text-secondary">
                        {[p.codigo_interno, p.marca, p.apresentacao].filter(Boolean).join(" · ")}
                      </small>
                    </td>
                    <td>{p.categoria_detalhe.nome}</td>
                    <td className="text-end text-nowrap">{formatarCentavos(p.preco_unitario_centavos)}</td>
                    <td className={`text-end text-nowrap ${p.abaixo_do_minimo ? "texto-alerta" : ""}`}>
                      {p.estoque_atual_unidades} un.
                      <small className="d-block text-secondary">mín. {p.estoque_minimo_unidades}</small>
                    </td>
                    {ehAdmin && (
                      <td className="text-end">
                        <button
                          type="button"
                          className="btn btn-sm btn-outline-secondary"
                          onClick={() => {
                            setFormulario({ produto: p });
                            setAviso("");
                          }}
                        >
                          Editar
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <Paginacao dados={lista} aoMudar={setPagina} desabilitado={produtos.carregando} />
      </section>

      <aside className="area-lateral">
        {formulario ? (
          <section className="painel-cartao">
            <FormProduto
              key={formulario.produto?.id ?? "novo"}
              produto={formulario.produto}
              categorias={categorias.dados ?? []}
              aoSalvar={aoSalvar}
              aoCancelar={() => setFormulario(null)}
            />
          </section>
        ) : (
          !ehAdmin && (
            <section className="painel-cartao">
              <h3 className="subtitulo mt-0">Somente consulta</h3>
              <p className="text-secondary small mb-0">
                Cadastro e alteração de produtos são feitos por um administrador.
              </p>
            </section>
          )
        )}
        {ehAdmin && !formulario && categorias.dados && (
          <Categorias
            categorias={categorias.dados}
            aoAlterar={() => {
              categorias.recarregar();
              produtos.recarregar();
            }}
          />
        )}
        {ehAdmin && categorias.erro && (
          <ErroCarregamento mensagem={categorias.erro} aoTentarDeNovo={categorias.recarregar} />
        )}
      </aside>
    </div>
  );
}
