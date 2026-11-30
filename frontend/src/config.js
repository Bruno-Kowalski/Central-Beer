/** Endereço da API (definido no build por VITE_API_URL). */
export const API_URL = (import.meta.env?.VITE_API_URL || "http://localhost:8000/api/v1").replace(/\/+$/, "");

/** Raiz do backend, usada pelo health check (fora de /api/v1). */
export const BACKEND_URL = API_URL.replace(/\/api\/v\d+$/, "");

/**
 * O plano gratuito do Render hiberna o backend após ~15 min sem uso e o
 * primeiro acesso pode levar até ~60 s. Por isso o timeout é generoso.
 */
export const TIMEOUT_MS = 60_000;

/** Depois desse tempo sem resposta, a tela avisa que o servidor está acordando. */
export const AVISO_LENTIDAO_MS = 2_500;
