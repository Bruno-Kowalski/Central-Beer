import api from "./client";

/** Todas as categorias (ativas e inativas), em ordem alfabética. A loja tem poucas: 1 página basta. */
export async function listarCategorias(signal) {
  const { data } = await api.get("/categorias/", { params: { page_size: 100, ordering: "nome" }, signal });
  return data.results;
}
