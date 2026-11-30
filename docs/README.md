# Documentação — CentralBeer

Esta pasta reúne a documentação do CentralBeer: o planejamento da Fase 1 (PDFs, diagramas e arquivos editáveis) e os registros da implementação na Fase 2.

Os PDFs da Fase 1 foram mantidos como registro do planejamento. Quando a implementação mudou uma decisão deles, a mudança está explicada nas [alterações na implementação](#alterações-na-implementação-fase-2) e nas [decisões de arquitetura](decisoes-de-arquitetura.md).

## Fase 2 — implementação

| Documento | Conteúdo |
| --- | --- |
| [API REST](api/README.md) | Convenções, autenticação JWT, endpoints por módulo, perfis, filtros e exemplos |
| [Integração Externa](integracao/README.md) | Emissão de NFC-e pela Focus NFe: fluxo, falhas, configuração e modo simulado |
| [Decisões de arquitetura (ADRs)](decisoes-de-arquitetura.md) | Monólito com SPA, banco, services, JWT, pagamentos, Focus NFe, hospedagem e desconto |
| [Segurança](seguranca/README.md) | Bandit, pip-audit e OWASP ZAP: achados, correções, riscos aceitos e reteste |
| [Matriz de Rastreabilidade](rastreabilidade/matriz-de-rastreabilidade.md) | Funcionalidades × casos de uso × entidades × componentes × endpoints × testes |
| Swagger (produção) | https://centralbeer-api.onrender.com/api/docs/ |

## Fase 1 — planejamento

| Área | Documento | Diagramas e arquivos editáveis |
| --- | --- | --- |
| Visão | [Documento de Visão](visao/Documento%20de%20Visao%20-%20CentralBeer.pdf) | — |
| Planejamento | [Planejamento](planejamento/Planejamento%20-%20CentralBeer.pdf) | — |
| Protótipos e identidade visual | [Protótipos e Identidade](prototipos/Prototipos%20e%20Identidade%20-%20CentralBeer.pdf) | — |
| Arquitetura | [Documento de Arquitetura](modelagem/arquitetura/Documento%20de%20Arquitetura%20-%20CentralBeer.pdf) | [Diagrama UML de Componentes](modelagem/arquitetura/diagrama%20UML%20de%20Componentes.pdf) · [.drawio](modelagem/arquitetura/diagrama%20UML%20de%20Componentes.drawio) |
| Banco de dados | [Modelo de Dados](modelagem/banco-de-dados/Modelo%20de%20Dados%20-%20CentralBeer.pdf) | [DER](modelagem/banco-de-dados/Diagrama%20DER.drawio.pdf) · [.drawio](modelagem/banco-de-dados/Diagrama%20DER.drawio) · [Modelo Lógico](modelagem/banco-de-dados/MODELO%20LOGICO.pdf) · [.mwb](modelagem/banco-de-dados/modelo_logico.mwb) |
| Casos de uso | [Casos de Uso](modelagem/casos-de-uso/Casos%20de%20Uso%20-%20CentralBeer.pdf) | [Diagrama UML](modelagem/casos-de-uso/Diagrama%20UML%20-%20Casos%20de%20Uso.pdf) · [.drawio](modelagem/casos-de-uso/Diagrama%20UML%20-%20Casos%20de%20Uso.drawio) |
| Classes | [Diagrama de Classes (documento)](modelagem/classes/Diagrama%20de%20Classes%20-%20CentralBeer.pdf) | [Diagrama UML](modelagem/classes/Diagrama%20de%20Classes.pdf) · [.drawio](modelagem/classes/Diagrama%20de%20Classes.drawio) |
| API | [Contrato Inicial da API](api/Contrato%20Inicial%20API%20-%20CentralBeer.pdf) | Ver [o que mudou](api/README.md#contrato-da-fase-1) |
| Integração externa | [Plano de Integração Externa](integracao/Plano%20de%20Integracao%20Externa%20-%20CentralBeer.pdf) (Open Food Facts, **substituído** pela Focus NFe) | — |

## Alterações na implementação (Fase 2)

### Modelo de dados e arquitetura

| Item | Fase 1 | Implementação |
| --- | --- | --- |
| Banco | SQLite | SQLite no desenvolvimento e PostgreSQL 18 (Neon) em produção ([ADR-002](decisoes-de-arquitetura.md#adr-002--sqlite-no-desenvolvimento-e-postgresql-neon-em-produção)) |
| PAGAMENTO | `UQ(venda, forma)`, até duas formas por venda | Sem a restrição única: vários pagamentos, repetindo a forma ([ADR-005](decisoes-de-arquitetura.md#adr-005--pagamentos-sem-limite-de-formas-com-repetição)) |
| VENDA | `total_centavos` | Também `subtotal_centavos`, `desconto_centavos`, `autorizador_desconto` (FK para USUARIO) e `motivo_desconto`, com o check `total = subtotal − desconto` ([ADR-008](decisoes-de-arquitetura.md#adr-008--desconto-com-autorização-assinada-de-administrador)) |
| PRODUTO | — | Campo `ncm` (8 dígitos ou vazio), usado na NFC-e |
| NOTA_FISCAL | — | Nova tabela `TB_NOTA_FISCAL`, um para um com VENDA ([ADR-006](decisoes-de-arquitetura.md#adr-006--emissão-de-nfc-e-pela-focus-nfe)) |
| Interface | Django Templates | SPA em React consumindo a API ([ADR-001](decisoes-de-arquitetura.md#adr-001--monólito-modular-com-frontend-spa-em-react)) |
| Autenticação | Sessão + CSRF e token na API | JWT ([ADR-004](decisoes-de-arquitetura.md#adr-004--autenticação-jwt-na-api-e-no-frontend)) |
| Hospedagem | PythonAnywhere | Render + Neon com Docker ([ADR-007](decisoes-de-arquitetura.md#adr-007--hospedagem-no-render-e-no-neon-com-docker)) |

As restrições de integridade do modelo (`CHECK` e `UNIQUE`) foram implementadas no próprio banco, nas migrations de cada app em `apps/<app>/migrations/`.

### Casos de uso

- **UC13** passou de "Consultar dados de produto no Open Food Facts" para **"Emitir NFC-e (Focus NFe)"**. A integração com o Open Food Facts não faz parte da implementação ([ADR-006](decisoes-de-arquitetura.md#adr-006--emissão-de-nfc-e-pela-focus-nfe)).
- **UC06 (Registrar venda)** ganhou o desconto autorizado por administrador ([ADR-008](decisoes-de-arquitetura.md#adr-008--desconto-com-autorização-assinada-de-administrador)) e o pagamento dividido sem limite de formas ([ADR-005](decisoes-de-arquitetura.md#adr-005--pagamentos-sem-limite-de-formas-com-repetição)).
- **UC09 (Cancelar venda)** passou a cancelar ou descartar a NFC-e da venda. Uma nota autorizada só pode ser cancelada em até 30 minutos.

A relação atualizada entre casos de uso, componentes, endpoints e testes está na [Matriz de Rastreabilidade](rastreabilidade/matriz-de-rastreabilidade.md).
