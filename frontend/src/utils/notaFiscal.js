/** Chave de acesso em grupos de 4 dígitos, como no DANFE. */
export const formatarChave = (chave) => (chave ? chave.replace(/(\d{4})(?=\d)/g, "$1 ") : "");

/** Só abre links https vindos da API (DANFE e QR Code da Focus/SEFAZ). */
export const linkSeguro = (url) => (url && url.startsWith("https://") ? url : null);
