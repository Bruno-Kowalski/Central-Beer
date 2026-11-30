/**
 * Converte um erro do axios numa mensagem para o usuário final.
 * O backend responde no formato {detail, codigo, erros}.
 */
export function mensagemDeErro(erro, padrao = "Não foi possível concluir a operação.") {
  if (erro?.code === "ECONNABORTED") {
    return "O servidor demorou demais para responder. Tente novamente em instantes.";
  }
  if (!erro?.response) {
    return "Não foi possível conectar ao servidor. Verifique sua conexão.";
  }
  const { status, data } = erro.response;
  if (status === 429) return "Muitas tentativas seguidas. Aguarde um minuto e tente novamente.";
  if (status >= 500) return "Erro no servidor. Tente novamente; se persistir, avise o administrador.";
  return data?.detail || padrao;
}

/** Erros por campo ({campo: ["mensagem"]}) para exibir junto dos inputs. */
export function errosDeCampo(erro) {
  const erros = erro?.response?.data?.erros;
  if (!erros || typeof erros !== "object") return {};
  return Object.fromEntries(
    Object.entries(erros).map(([campo, mensagens]) => [campo, [].concat(mensagens).join(" ")]),
  );
}

/** Código estável do erro (ex.: "estoque_insuficiente"), para tratamentos específicos. */
export function codigoDeErro(erro) {
  return erro?.response?.data?.codigo || null;
}
