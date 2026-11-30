import api from "../api/client";

/** Lê o nome do arquivo do cabeçalho Content-Disposition (exposto pelo CORS do backend). */
export function nomeDoArquivo(contentDisposition, padrao) {
  const encontrado = /filename="?([^";]+)"?/i.exec(contentDisposition || "");
  return encontrado ? encontrado[1] : padrao;
}

/**
 * Baixa um CSV autenticado (o token vai no header, então um <a href> simples não serve).
 * Com responseType "blob", o corpo de um erro também chega como Blob: ele é convertido
 * de volta para JSON para que `mensagemDeErro` mostre o `detail` do servidor.
 */
export async function baixarCsv(caminho, params, nomePadrao) {
  let resposta;
  try {
    resposta = await api.get(caminho, { params: { ...params, formato: "csv" }, responseType: "blob" });
  } catch (erro) {
    const corpo = erro.response?.data;
    if (corpo instanceof Blob) {
      try {
        erro.response.data = JSON.parse(await corpo.text());
      } catch {
        erro.response.data = {};
      }
    }
    throw erro;
  }

  const url = URL.createObjectURL(resposta.data);
  const link = document.createElement("a");
  link.href = url;
  link.download = nomeDoArquivo(resposta.headers["content-disposition"], nomePadrao);
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
