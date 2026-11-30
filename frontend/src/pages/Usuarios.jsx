import { useCallback, useState } from "react";

import api from "../api/client";
import { errosDeCampo, mensagemDeErro } from "../api/erros";
import { Carregando, ErroCarregamento, Vazio } from "../components/Estado";
import Paginacao from "../components/Paginacao";
import { OPCOES_ATIVO } from "../constantes";
import { useApi } from "../hooks/useApi";
import { useAuth } from "../hooks/useAuth";
import { useValorAtrasado } from "../hooks/useValorAtrasado";
import { formatarDataHora, NOMES_PERFIL } from "../utils/formatacao";
import { semVazios } from "../utils/parametros";

// --- Formulário ------------------------------------------------------------------

function FormUsuario({ usuario, aoSalvar, aoCancelar }) {
  const { usuario: logado } = useAuth();
  const novo = !usuario;
  const proprio = !novo && usuario.id === logado.id;
  const [campos, setCampos] = useState(() => ({
    username: usuario?.username ?? "",
    nome: usuario?.nome ?? "",
    perfil: usuario?.perfil ?? "ATENDENTE",
    ativo: usuario?.ativo ?? true,
    senha: "",
    confirmacao: "",
  }));
  const [erros, setErros] = useState({});
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);

  const alterar = (campo) => (evento) => {
    const valor = evento.target.type === "checkbox" ? evento.target.checked : evento.target.value;
    setCampos((atual) => ({ ...atual, [campo]: valor }));
  };

  async function salvar(evento) {
    evento.preventDefault();
    const encontrados = {};
    if (novo && !campos.username.trim()) encontrados.username = "Informe o nome de acesso.";
    if (!campos.nome.trim()) encontrados.nome = "Informe o nome.";
    if (novo && !campos.senha) encontrados.password = "Informe a senha inicial.";
    if (campos.senha && campos.senha !== campos.confirmacao) encontrados.confirmacao = "As senhas não conferem.";
    setErros(encontrados);
    setErro("");
    if (Object.keys(encontrados).length) return;

    const corpo = { nome: campos.nome.trim(), perfil: campos.perfil, ativo: campos.ativo };
    if (campos.senha) corpo.password = campos.senha;
    setEnviando(true);
    try {
      if (novo) {
        await api.post("/usuarios/", { ...corpo, username: campos.username.trim() });
      } else {
        await api.patch(`/usuarios/${usuario.id}/`, corpo);
      }
      const sessoes = !novo && (campos.senha || (usuario.ativo && !campos.ativo));
      aoSalvar(
        (novo ? "Usuário criado." : "Usuário atualizado.") + (sessoes ? " As sessões abertas dele foram encerradas." : ""),
      );
    } catch (falha) {
      setErro(mensagemDeErro(falha));
      setErros(errosDeCampo(falha));
    } finally {
      setEnviando(false);
    }
  }

  const campoTexto = (campo, rotulo, props = {}, chaveErro = campo) => (
    <div className="mb-3">
      <label htmlFor={`usuario-${campo}`} className="form-label">
        {rotulo}
      </label>
      <input
        id={`usuario-${campo}`}
        className={`form-control ${erros[chaveErro] ? "is-invalid" : ""}`}
        value={campos[campo]}
        onChange={alterar(campo)}
        {...props}
      />
      {erros[chaveErro] && <div className="invalid-feedback">{erros[chaveErro]}</div>}
    </div>
  );

  return (
    <form onSubmit={salvar} noValidate autoComplete="off">
      <h3 className="subtitulo mt-0">{novo ? "Novo usuário" : `Editar: ${usuario.nome}`}</h3>
      {novo ? (
        campoTexto("username", "Nome de acesso", { maxLength: 150, autoComplete: "off", autoFocus: true })
      ) : (
        <p className="small text-secondary">
          Nome de acesso: <strong className="text-light">{usuario.username}</strong> (não pode ser alterado)
        </p>
      )}
      {campoTexto("nome", "Nome completo", { maxLength: 150 })}
      <div className="mb-3">
        <label htmlFor="usuario-perfil" className="form-label">
          Perfil
        </label>
        <select
          id="usuario-perfil"
          className={`form-select ${erros.perfil ? "is-invalid" : ""}`}
          value={campos.perfil}
          onChange={alterar("perfil")}
          disabled={proprio}
        >
          {Object.entries(NOMES_PERFIL).map(([valor, nome]) => (
            <option key={valor} value={valor}>
              {nome}
            </option>
          ))}
        </select>
        {erros.perfil && <div className="invalid-feedback">{erros.perfil}</div>}
      </div>
      {campoTexto(
        "senha",
        novo ? "Senha inicial" : "Nova senha (deixe em branco para manter)",
        { type: "password", autoComplete: "new-password" },
        "password",
      )}
      {campos.senha && campoTexto("confirmacao", "Confirme a senha", { type: "password", autoComplete: "new-password" })}
      <p className="form-text mt-0">Mínimo de 8 caracteres; não pode ser comum nem só números.</p>
      <div className="form-check form-switch mb-3">
        <input
          id="usuario-ativo"
          className="form-check-input"
          type="checkbox"
          role="switch"
          checked={campos.ativo}
          onChange={alterar("ativo")}
          disabled={proprio}
        />
        <label htmlFor="usuario-ativo" className="form-check-label">
          Ativo (pode entrar no sistema)
        </label>
      </div>
      {proprio && (
        <p className="form-text">Você não pode inativar nem rebaixar a própria conta: peça a outro administrador.</p>
      )}
      <div className="d-flex gap-2">
        <button type="submit" className="btn btn-primary" disabled={enviando}>
          {enviando ? "Salvando..." : "Salvar"}
        </button>
        <button type="button" className="btn btn-outline-secondary" onClick={aoCancelar} disabled={enviando}>
          Cancelar
        </button>
      </div>
      {erro && <div className="alert alert-danger py-2 mt-3 mb-0">{erro}</div>}
    </form>
  );
}

// --- Página ------------------------------------------------------------------------

export default function Usuarios() {
  const [busca, setBusca] = useState("");
  const [filtros, setFiltros] = useState({ perfil: "", ativo: "true" });
  const [pagina, setPagina] = useState(1);
  const [formulario, setFormulario] = useState(null); // null | { usuario: null (novo) | usuario }
  const [aviso, setAviso] = useState("");
  const buscaAtrasada = useValorAtrasado(busca.trim());

  const carregar = useCallback(
    (signal) =>
      api
        .get("/usuarios/", { params: semVazios({ ...filtros, busca: buscaAtrasada, page: pagina }), signal })
        .then((r) => r.data),
    [filtros, buscaAtrasada, pagina],
  );
  const { dados, erro, carregando, recarregar } = useApi(carregar);

  const filtrar = (campo) => (evento) => {
    setFiltros((atual) => ({ ...atual, [campo]: evento.target.value }));
    setPagina(1);
  };

  const abrir = (usuario) => {
    setFormulario({ usuario });
    setAviso("");
  };

  return (
    <div className="pagina-grade">
      <section className="painel-cartao area-principal">
        <div className="cabecalho-pagina">
          <div>
            <span className="eyebrow">ACESSO</span>
            <h2>Usuários</h2>
          </div>
          <button type="button" className="btn btn-primary btn-sm" onClick={() => abrir(null)}>
            Novo usuário
          </button>
        </div>
        <div className="barra-filtros">
          <input
            type="search"
            className="form-control"
            placeholder="Buscar por nome ou acesso"
            aria-label="Buscar usuários"
            value={busca}
            onChange={(e) => {
              setBusca(e.target.value);
              setPagina(1);
            }}
          />
          <select className="form-select" aria-label="Perfil" value={filtros.perfil} onChange={filtrar("perfil")}>
            <option value="">Todos os perfis</option>
            {Object.entries(NOMES_PERFIL).map(([valor, nome]) => (
              <option key={valor} value={valor}>
                {nome}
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
        </div>

        {aviso && <div className="alert alert-success py-2">{aviso}</div>}
        {erro && <ErroCarregamento mensagem={erro} aoTentarDeNovo={recarregar} />}
        {!dados && carregando && <Carregando texto="Carregando usuários..." />}
        {dados && dados.results.length === 0 && <Vazio>Nenhum usuário encontrado.</Vazio>}
        {dados && dados.results.length > 0 && (
          <div className={`table-responsive ${carregando ? "carregando-sobre" : ""}`}>
            <table className="table tabela-escura align-middle">
              <thead>
                <tr>
                  <th>Nome</th>
                  <th>Perfil</th>
                  <th>Último acesso</th>
                  <th aria-label="Ações" />
                </tr>
              </thead>
              <tbody>
                {dados.results.map((u) => (
                  <tr key={u.id} className={u.ativo ? "" : "linha-inativa"}>
                    <td>
                      <strong>{u.nome}</strong>
                      {!u.ativo && <span className="badge text-bg-secondary ms-2">Inativo</span>}
                      <small className="d-block text-secondary">{u.username}</small>
                    </td>
                    <td>{NOMES_PERFIL[u.perfil]}</td>
                    <td className="text-nowrap">{u.ultimo_acesso ? formatarDataHora(u.ultimo_acesso) : "Nunca"}</td>
                    <td className="text-end">
                      <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => abrir(u)}>
                        Editar
                      </button>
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
          {formulario ? (
            <FormUsuario
              key={formulario.usuario?.id ?? "novo"}
              usuario={formulario.usuario}
              aoSalvar={(mensagem) => {
                setFormulario(null);
                setAviso(mensagem);
                recarregar();
              }}
              aoCancelar={() => setFormulario(null)}
            />
          ) : (
            <>
              <h3 className="subtitulo mt-0">Contas de acesso</h3>
              <p className="text-secondary small mb-0">
                Usuários não são excluídos: inative quem não deve mais entrar. Trocar a senha ou inativar encerra as
                sessões abertas da pessoa. A loja sempre mantém pelo menos um administrador ativo.
              </p>
            </>
          )}
        </section>
      </aside>
    </div>
  );
}
