# Decisões de arquitetura (ADRs)

Esta pasta registra as decisões de arquitetura do CentralBeer no formato ADR (*Architecture Decision Record*). Cada registro traz o contexto, a decisão, as consequências e as alternativas consideradas.

O [Documento de Arquitetura](../Documento%20de%20Arquitetura%20-%20CentralBeer.pdf) da Fase 1 continua valendo como descrição do planejamento. Quando a implementação mudou uma decisão dele, o ADR correspondente indica o que foi **substituído**.

| ADR | Decisão | Situação | Em relação à Fase 1 |
| --- | --- | --- | --- |
| [ADR-001](ADR-001-monolito-modular-com-spa.md) | Monólito modular com frontend SPA em React | Aceita | Mantém o monólito; substitui Django Templates por React |
| [ADR-002](ADR-002-banco-de-dados.md) | SQLite no desenvolvimento e PostgreSQL (Neon) em produção | Aceita | Substitui "SQLite na primeira versão" |
| [ADR-003](ADR-003-regras-de-negocio-em-services.md) | Regras de negócio centralizadas em `services.py` | Aceita | Mantida |
| [ADR-004](ADR-004-autenticacao-jwt.md) | Autenticação JWT na API e no frontend | Aceita | Substitui sessão + CSRF na interface e token na API |
| [ADR-005](ADR-005-pagamentos-multiplos.md) | Pagamentos sem limite de formas, com repetição | Aceita | Substitui "até duas" / "até três" formas sem repetição |
| [ADR-006](ADR-006-integracao-focus-nfe.md) | Emissão de NFC-e pela Focus NFe | Aceita | Substitui a integração com o Open Food Facts |
| [ADR-007](ADR-007-hospedagem-render-neon.md) | Hospedagem no Render e no Neon com Docker | Aceita | Substitui o PythonAnywhere |
| [ADR-008](ADR-008-desconto-autorizado.md) | Desconto com autorização assinada de administrador | Aceita | Funcionalidade nova |
