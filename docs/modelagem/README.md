# Modelagem

Esta pasta reúne os artefatos de modelagem do projeto CentralBeer.

## Arquitetura

- [Documento de Arquitetura - CentralBeer](https://github.com/Bruno-Kowalski/Central-Beer/blob/main/docs/modelagem/arquitetura/Documento%20de%20Arquitetura%20-%20CentralBeer.pdf)
- [Diagrama UML de Componentes](https://github.com/Bruno-Kowalski/Central-Beer/blob/main/docs/modelagem/arquitetura/diagrama%20UML%20de%20Componentes.pdf)
- [Arquivo editável do Diagrama UML de Componentes](https://github.com/Bruno-Kowalski/Central-Beer/blob/main/docs/modelagem/arquitetura/diagrama%20UML%20de%20Componentes.drawio)

## Banco de Dados

- [Modelo de Dados - CentralBeer](https://github.com/Bruno-Kowalski/Central-Beer/blob/main/docs/modelagem/banco-de-dados/Modelo%20de%20Dados%20-%20CentralBeer.pdf)
- [Diagrama Entidade-Relacionamento (DER)](https://github.com/Bruno-Kowalski/Central-Beer/blob/main/docs/modelagem/banco-de-dados/Diagrama%20DER.drawio.pdf)
- [Arquivo editável do DER](https://github.com/Bruno-Kowalski/Central-Beer/blob/main/docs/modelagem/banco-de-dados/Diagrama%20DER.drawio)
- [Modelo Lógico](https://github.com/Bruno-Kowalski/Central-Beer/blob/main/docs/modelagem/banco-de-dados/MODELO%20LOGICO.pdf)
- [Arquivo editável do Modelo Lógico](https://github.com/Bruno-Kowalski/Central-Beer/blob/main/docs/modelagem/banco-de-dados/modelo_logico.mwb)

## Casos de Uso

- [Casos de Uso - CentralBeer](https://github.com/Bruno-Kowalski/Central-Beer/blob/main/docs/modelagem/casos-de-uso/Casos%20de%20Uso%20-%20CentralBeer.pdf)
- [Diagrama UML - Casos de Uso](https://github.com/Bruno-Kowalski/Central-Beer/blob/main/docs/modelagem/casos-de-uso/Diagrama%20UML%20-%20Casos%20de%20Uso.pdf)
- [Arquivo editável do Diagrama UML - Casos de Uso](https://github.com/Bruno-Kowalski/Central-Beer/blob/main/docs/modelagem/casos-de-uso/Diagrama%20UML%20-%20Casos%20de%20Uso.drawio)

## Classes

- [Diagrama de Classes - CentralBeer](https://github.com/Bruno-Kowalski/Central-Beer/blob/main/docs/modelagem/classes/Diagrama%20de%20Classes%20-%20CentralBeer.pdf)
- [Diagrama UML de Classes](https://github.com/Bruno-Kowalski/Central-Beer/blob/main/docs/modelagem/classes/Diagrama%20de%20Classes.pdf)
- [Arquivo editável do Diagrama de Classes](https://github.com/Bruno-Kowalski/Central-Beer/blob/main/docs/modelagem/classes/Diagrama%20de%20Classes.drawio)

## Alterações na implementação (Fase 2)

Os documentos acima registram o planejamento da Fase 1. Na implementação, o modelo de dados e a arquitetura mudaram nestes pontos:

| Item | Fase 1 | Implementação |
| --- | --- | --- |
| Banco | SQLite | SQLite no desenvolvimento e PostgreSQL 18 (Neon) em produção ([ADR-002](arquitetura/decisoes/ADR-002-banco-de-dados.md)) |
| PAGAMENTO | `UQ(venda, forma)`, até duas formas por venda | Sem a restrição única: vários pagamentos, repetindo a forma ([ADR-005](arquitetura/decisoes/ADR-005-pagamentos-multiplos.md)) |
| VENDA | `total_centavos` | Também `subtotal_centavos`, `desconto_centavos`, `autorizador_desconto` (FK para USUARIO) e `motivo_desconto`, com o check `total = subtotal − desconto` ([ADR-008](arquitetura/decisoes/ADR-008-desconto-autorizado.md)) |
| PRODUTO | — | Campo `ncm` (8 dígitos ou vazio), usado na NFC-e |
| NOTA_FISCAL | — | Nova tabela `TB_NOTA_FISCAL`, um para um com VENDA ([ADR-006](arquitetura/decisoes/ADR-006-integracao-focus-nfe.md)) |
| Interface | Django Templates | SPA em React consumindo a API ([ADR-001](arquitetura/decisoes/ADR-001-monolito-modular-com-spa.md)) |
| Autenticação | Sessão + CSRF e token na API | JWT ([ADR-004](arquitetura/decisoes/ADR-004-autenticacao-jwt.md)) |

As restrições de integridade do modelo (`CHECK` e `UNIQUE`) foram implementadas no próprio banco, nas migrations de cada app em `apps/<app>/migrations/`.
