# Matriz de Rastreabilidade — CentralBeer

Esta matriz relaciona as funcionalidades do CentralBeer com os casos de uso, as entidades do modelo de dados, os componentes da arquitetura (apps Django e telas React), os endpoints da API REST e os testes automatizados.

Ela foi criada na Fase 1 e **atualizada na Fase 2** para refletir a implementação: a API passou a cobrir também as operações de escrita, a autenticação passou a ser JWT e o UC13 passou a tratar da emissão de NFC-e (Focus NFe) em vez da consulta ao Open Food Facts.

## Matriz

Os endpoints são relativos a `/api/v1/`.

| Funcionalidade | Caso de uso | Entidades | Componentes | Endpoints | Testes |
|---|---|---|---|---|---|
| Autenticação e controle de acesso | UC01 — Autenticar-se | USUARIO | `usuarios`, `core` · tela Login | `POST auth/login/`, `auth/refresh/`, `auth/logout/`, `auth/verify/` e `GET auth/me/` | `apps/usuarios/tests/test_auth.py` |
| Cadastro, consulta e manutenção de produtos | UC02 — Gerenciar produtos | PRODUTO, CATEGORIA | `produtos` · tela Produtos | `categorias/`, `produtos/`, `produtos/{id}/` e `produtos/codigo-barras/{codigo}/` | `apps/produtos/tests/` |
| Entrada de mercadorias | UC03 — Registrar entrada de mercadorias | PRODUTO, MOVIMENTACAO_ESTOQUE, USUARIO | `estoque`, `produtos` · tela Estoque | `POST estoque/entradas/` e `GET movimentacoes/` | `apps/estoque/tests/` |
| Ajustes e correções de estoque | UC04 — Ajustar estoque | PRODUTO, MOVIMENTACAO_ESTOQUE, USUARIO | `estoque` · tela Estoque | `POST estoque/ajustes/`, `GET estoque/` e `GET movimentacoes/` | `apps/estoque/tests/` |
| Abertura de caixa | UC05 — Abrir caixa | CAIXA, USUARIO | `caixa` · tela Caixa | `POST caixas/abrir/` e `GET caixas/atual/` | `apps/caixa/tests/` |
| Registro e finalização de venda (com desconto autorizado) | UC06 — Registrar venda | VENDA, ITEM_VENDA, PAGAMENTO, PRODUTO, MOVIMENTACAO_ESTOQUE, CAIXA, USUARIO, NOTA_FISCAL | `vendas`, `estoque`, `caixa`, `integracoes` · tela PDV | `POST vendas/`, `POST vendas/autorizar-desconto/` e `GET vendas/{id}/` | `apps/vendas/tests/` (inclui concorrência e desconto) |
| Retirada ou reforço de caixa | UC07 — Registrar retirada ou reforço de caixa | CAIXA, MOVIMENTACAO_CAIXA, USUARIO | `caixa` · tela Caixa | `GET`/`POST caixas/{id}/movimentacoes/` | `apps/caixa/tests/` |
| Fechamento e conferência do caixa | UC08 — Fechar caixa | CAIXA, CONFERENCIA_CAIXA, MOVIMENTACAO_CAIXA, VENDA, PAGAMENTO, USUARIO | `caixa`, `relatorios` · tela Caixa | `GET caixas/{id}/resumo/` e `POST caixas/{id}/fechar/` | `apps/caixa/tests/` |
| Cancelamento integral de venda | UC09 — Cancelar venda | VENDA, MOVIMENTACAO_ESTOQUE, PRODUTO, CAIXA, USUARIO, NOTA_FISCAL | `vendas`, `estoque`, `caixa`, `integracoes` · tela Vendas | `POST vendas/{id}/cancelar/` | `apps/vendas/tests/` e `apps/integracoes/tests/` |
| Consulta de relatórios | UC10 — Consultar relatórios | PRODUTO, MOVIMENTACAO_ESTOQUE, VENDA, ITEM_VENDA, PAGAMENTO, CAIXA, MOVIMENTACAO_CAIXA, CONFERENCIA_CAIXA | `relatorios` · tela Relatórios | `GET relatorios/estoque/`, `relatorios/vendas/` e `relatorios/caixas/{id}/fechamento/` (com `?formato=csv`) | `apps/relatorios/tests/` |
| Gerenciamento de usuários e permissões | UC11 — Gerenciar usuários e permissões | USUARIO | `usuarios` · tela Usuários | `GET`/`POST usuarios/`, `GET`/`PATCH usuarios/{id}/` | `apps/usuarios/tests/` |
| Consumo da API por clientes externos | UC12 — Consultar API REST | Todas | API REST (DRF + JWT) · Swagger em `/api/docs/` | Todos os endpoints de `/api/v1/` | Testes de API em cada app e validação do schema OpenAPI |
| Emissão de NFC-e | UC13 — Emitir NFC-e (Focus NFe) | NOTA_FISCAL, VENDA, ITEM_VENDA, PRODUTO (NCM) | `integracoes` · tela Notas fiscais | `GET notas-fiscais/`, `notas-fiscais/contagem/`, `notas-fiscais/configuracao/`; `POST notas-fiscais/{id}/transmitir/` e `notas-fiscais/transmitir-pendentes/` · API externa: Focus NFe `/v2/nfce` | `apps/integracoes/tests/` |

## Observações

- **API completa:** a Fase 1 previa uma API só de leitura, com as operações de escrita feitas pela interface com sessão do Django. Na implementação, a interface é uma SPA React que usa a própria API para tudo, autenticada com JWT ([ADR-001](../decisoes-de-arquitetura.md#adr-001--monólito-modular-com-frontend-spa-em-react) e [ADR-004](../decisoes-de-arquitetura.md#adr-004--autenticação-jwt-na-api-e-no-frontend)).
- **UC13:** o caso de uso da Fase 1 ("Consultar dados de produto no Open Food Facts") foi substituído pela emissão de NFC-e ([ADR-006](../decisoes-de-arquitetura.md#adr-006--emissão-de-nfc-e-pela-focus-nfe)). O PDF de Casos de Uso foi mantido como registro do planejamento.
- **Entidades novas:** NOTA_FISCAL (`TB_NOTA_FISCAL`), o campo NCM em PRODUTO e os campos de desconto em VENDA (`subtotal_centavos`, `desconto_centavos`, `autorizador_desconto`, `motivo_desconto`). A restrição `UQ(venda, forma)` de PAGAMENTO foi removida ([ADR-005](../decisoes-de-arquitetura.md#adr-005--pagamentos-sem-limite-de-formas-com-repetição)).
- A lista completa de endpoints, perfis e filtros está em [docs/api/README.md](../api/README.md).
