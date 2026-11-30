# ADR-001 — Monólito modular com frontend SPA em React

- **Situação:** aceita
- **Data:** 29/11/2026
- **Em relação à Fase 1:** mantém o monólito modular; substitui a interface em Django Templates por uma SPA em React

## Contexto

O Documento de Arquitetura da Fase 1 previa um monólito Django com a interface renderizada por Django Templates e uma API REST separada, inicialmente só de leitura.

Na Fase 2, a autenticação da API passou a ser JWT ([ADR-004](ADR-004-autenticacao-jwt.md)) e todas as operações (cadastros, vendas, caixa) precisavam estar disponíveis na API. Manter, ao mesmo tempo, telas em templates com sessão e uma API completa com JWT duplicaria validações e fluxos.

## Decisão

- O backend continua sendo **um único projeto Django** (monólito), dividido em apps por domínio: `core`, `usuarios`, `produtos`, `estoque`, `caixa`, `vendas`, `relatorios` e `integracoes`. Não há microsserviços, mensageria nem Redis.
- A interface é uma **SPA em React** (Vite, React Router, axios e Bootstrap) na pasta `frontend/`, que consome **somente a API REST**, como qualquer outro cliente.
- O estado do frontend usa apenas hooks nativos (`useState`, `useContext`), sem Redux.

## Consequências

- Uma única API serve a interface e consumidores externos: as regras ficam em um só lugar e a interface não tem acesso privilegiado.
- Frontend e backend são publicados separadamente (site estático + serviço web) e se comunicam por HTTPS com CORS restrito à origem do frontend.
- O frontend pode pré-calcular totais e troco para dar retorno imediato, mas **o servidor recalcula tudo** e é a fonte da verdade.
- Exige um processo de build (Node) a mais e a configuração de CORS.

## Alternativas consideradas

- **Django Templates + HTMX:** menos peças, mas exigiria uma segunda forma de autenticação (sessão) ao lado do JWT da API.
- **Microsserviços:** desproporcional ao escopo de uma loja com um caixa.
