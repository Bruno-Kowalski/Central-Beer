# API REST — CentralBeer

A API REST do CentralBeer expõe **todas as operações do sistema**. A interface React usa exclusivamente esta API, e qualquer outro cliente pode consumi-la com um token JWT.

| | Endereço |
| --- | --- |
| Base (produção) | `https://centralbeer-api.onrender.com/api/v1/` |
| Swagger UI | https://centralbeer-api.onrender.com/api/docs/ |
| ReDoc | https://centralbeer-api.onrender.com/api/redoc/ |
| Schema OpenAPI 3 | https://centralbeer-api.onrender.com/api/schema/ |
| Base (local) | `http://localhost:8000/api/v1/` |

O Swagger é a referência completa: ele traz cada campo, os exemplos e as respostas de erro de todas as rotas. Este documento resume as convenções e o mapa de endpoints.

> No plano gratuito do Render, a primeira requisição depois de alguns minutos sem uso pode levar até 1 minuto (o servidor acorda).

---

## Convenções

- **Formato:** JSON, em UTF-8.
- **Datas:** ISO 8601 com fuso (`2026-11-30T13:17:09-03:00`). Os filtros `data_inicio`/`data_fim` aceitam `AAAA-MM-DD` e usam o horário de Brasília.
- **Dinheiro:** sempre em **centavos inteiros**, em campos terminados em `_centavos` (`4750` = R$ 47,50).
- **Estoque:** sempre em **unidades inteiras**. Vendas e entradas por `CAIXA` são convertidas com `unidades_por_caixa`.
- **Paginação:** 20 itens por página (`?page=2`, `?page_size=50`):

  ```json
  {"count": 42, "page": 1, "page_size": 20, "next": "…?page=2", "previous": null, "results": []}
  ```

- **Ordenação:** `?ordering=campo` ou `?ordering=-campo` nas listas.
- **Erros:** sempre no mesmo formato, com um `codigo` estável para o cliente tratar:

  ```json
  {"detail": "Estoque insuficiente para concluir a venda.", "codigo": "estoque_insuficiente", "erros": {"itens": ["…"]}}
  ```

| HTTP | Quando |
| --- | --- |
| 400 | Dados inválidos ou regra de negócio violada (`estoque_insuficiente`, `caixa_nao_aberto`, `desconto_invalido`…) |
| 401 | Sem token, token inválido ou vencido |
| 403 | Perfil sem permissão, ou autorização de administrador negada |
| 404 | Recurso não encontrado |
| 409 | Conflito com o estado atual (`caixa_ja_aberto`, `produto_com_historico`, `caixa_fechado`…) |
| 429 | Limite de requisições excedido |
| 502 | Serviço externo (Focus NFe) indisponível ou não configurado |

- **Limites:** 1000 requisições/hora por usuário, 30/minuto sem autenticação e **10/minuto** no login e nas rotas que conferem a senha de um administrador (cancelar venda e autorizar desconto).

---

## Autenticação JWT

| Método | Rota | Corpo → resposta |
| --- | --- | --- |
| `POST` | `/auth/login/` | `{username, password}` → `{access, refresh, usuario: {id, username, nome, perfil}}` |
| `POST` | `/auth/refresh/` | `{refresh}` → `{access, refresh}` — o refresh antigo é revogado (rotação) |
| `POST` | `/auth/logout/` | `{refresh}` → 205; revoga o refresh token. Não exige o access. |
| `POST` | `/auth/verify/` | `{token}` → 200 se válido |
| `GET` | `/auth/me/` | dados do usuário logado |

- O **access** vale 30 minutos e vai no cabeçalho `Authorization: Bearer <access>`.
- O **refresh** vale 1 dia. Cada renovação devolve um par novo, e o refresh usado deixa de valer.
- Usuário inativo não consegue entrar. Inativar o usuário ou trocar a senha dele revoga todos os seus refresh tokens.

```bash
# 1) Login
curl -X POST https://centralbeer-api.onrender.com/api/v1/auth/login/ \
     -H "Content-Type: application/json" \
     -d '{"username": "seu-usuario", "password": "sua-senha"}'

# 2) Chamada autenticada
curl "https://centralbeer-api.onrender.com/api/v1/produtos/?busca=pilsen&ativo=true" \
     -H "Authorization: Bearer <access>"
```

**No Swagger:** execute `POST /api/v1/auth/login/`, copie o `access`, clique em **Authorize** e cole o token. O prefixo `Bearer` é adicionado automaticamente.

A decisão e o trade-off do armazenamento do token no navegador estão no [ADR-004](../decisoes-de-arquitetura.md#adr-004--autenticação-jwt-na-api-e-no-frontend).

---

## Endpoints

**Perfis:** *Todos* = qualquer usuário autenticado e ativo (Administrador ou Atendente); *Admin* = somente Administrador. As permissões são validadas no servidor.

### Produtos e categorias

| Método | Rota | Perfil | Observações |
| --- | --- | --- | --- |
| `GET` | `/categorias/` | Todos | Filtros: `busca`, `ativo` |
| `POST` | `/categorias/` | Admin | Nome único, sem diferenciar maiúsculas |
| `GET` `PUT` `PATCH` `DELETE` | `/categorias/{id}/` | GET: Todos · escrita: Admin | Categoria com produtos → 409 (inative em vez de excluir) |
| `GET` | `/produtos/` | Todos | Filtros: `busca` (nome, marca, códigos), `categoria`, `ativo`, `abaixo_minimo` |
| `POST` | `/produtos/` | Admin | `estoque_atual_unidades` é somente leitura; o saldo muda pelas rotas de estoque |
| `GET` `PUT` `PATCH` `DELETE` | `/produtos/{id}/` | GET: Todos · escrita: Admin | Produto com histórico → 409 `produto_com_historico` (inative com `ativo=false`) |
| `GET` | `/produtos/codigo-barras/{codigo}/` | Todos | Atalho do leitor de código de barras no PDV |

### Estoque

| Método | Rota | Perfil | Observações |
| --- | --- | --- | --- |
| `GET` | `/estoque/` | Todos | Saldos. Filtros: `produto`, `busca`, `categoria`, `ativo`, `abaixo_minimo` |
| `POST` | `/estoque/entradas/` | Admin | `{produto_id, modo: UNIDADE\|CAIXA, quantidade, motivo?}` |
| `POST` | `/estoque/ajustes/` | Admin | `{produto_id, tipo: AJUSTE_POSITIVO\|AJUSTE_NEGATIVO, quantidade_unidades, motivo}` — o saldo nunca fica negativo |
| `GET` | `/movimentacoes/` · `/movimentacoes/{id}/` | Admin | Histórico. Filtros: `produto`, `usuario`, `tipo`, `data_inicio`, `data_fim` |

### Caixa

| Método | Rota | Perfil | Observações |
| --- | --- | --- | --- |
| `GET` | `/caixas/` · `/caixas/{id}/` | Todos | Filtros: `status`, `operador`, `data_inicio`, `data_fim` |
| `GET` | `/caixas/atual/` | Todos | Caixa aberto no momento (404 se nenhum) |
| `POST` | `/caixas/abrir/` | Todos | `{valor_inicial_centavos}` — apenas um caixa aberto por vez (409 `caixa_ja_aberto`) |
| `GET` `POST` | `/caixas/{id}/movimentacoes/` | Todos | Retirada ou reforço: `{tipo: RETIRADA\|REFORCO, valor_centavos, motivo}` |
| `GET` | `/caixas/{id}/resumo/` | Todos | Inicial, vendas por forma, retiradas, reforços, cancelamentos e esperado por forma |
| `POST` | `/caixas/{id}/fechar/` | Todos | `{conferencias: [{forma_pagamento, valor_conferido_centavos}]}` → resumo final com as diferenças |

### Vendas

| Método | Rota | Perfil | Observações |
| --- | --- | --- | --- |
| `GET` | `/vendas/` | Todos | Resumo, sem itens. Filtros: `data_inicio`, `data_fim`, `status`, `caixa`, `atendente` |
| `GET` | `/vendas/{id}/` | Todos | Com itens, pagamentos, desconto e NFC-e |
| `POST` | `/vendas/` | Todos | Finaliza a venda (201). Repetir o mesmo `operacao_uid` devolve a venda já criada (200), sem duplicar. |
| `POST` | `/vendas/autorizar-desconto/` | Todos | Confere a senha de um administrador e devolve uma autorização válida por 15 minutos ([ADR-008](../decisoes-de-arquitetura.md#adr-008--desconto-com-autorização-assinada-de-administrador)) |
| `POST` | `/vendas/{id}/cancelar/` | Todos, com autorização de Admin | `{motivo, autorizador_username?, autorizador_senha?}` — estorna o estoque e cancela ou descarta a NFC-e |

Exemplo de finalização com pagamento dividido:

```json
{
  "operacao_uid": "6f1c2b9e-5c1a-4a7e-9d1e-3b1f2a0c9d11",
  "itens": [
    {"produto_id": 15, "modo_venda": "CAIXA", "quantidade": 2},
    {"produto_id": 22, "modo_venda": "UNIDADE", "quantidade": 3}
  ],
  "pagamentos": [
    {"forma": "PIX", "valor_aplicado_centavos": 8000},
    {"forma": "DINHEIRO", "valor_aplicado_centavos": 4750, "valor_recebido_centavos": 5000}
  ]
}
```

- **Preços e totais são sempre recalculados no servidor**; o cliente não envia preço nem total.
- A soma de `valor_aplicado_centavos` precisa ser igual ao total. A mesma forma pode se repetir ([ADR-005](../decisoes-de-arquitetura.md#adr-005--pagamentos-sem-limite-de-formas-com-repetição)).
- Pagamento em DINHEIRO sem `valor_recebido_centavos` assume o valor exato, sem troco.
- Com desconto, envie também `"desconto": {"tipo": "PERCENTUAL", "valor": 1000, "motivo": "Cliente fiel", "autorizacao": "<devolvida por autorizar-desconto>"}`.
- **Cancelamento:** um administrador logado informa só o `motivo`; um atendente informa também usuário e senha de um administrador. Só é possível cancelar vendas do caixa aberto e, se a NFC-e estiver autorizada, em até 30 minutos após a autorização.

### Notas fiscais (NFC-e)

| Método | Rota | Perfil | Observações |
| --- | --- | --- | --- |
| `GET` | `/notas-fiscais/` · `/notas-fiscais/{id}/` | Todos | Filtros: `situacao` (`pendentes`, `autorizadas`, `canceladas`, `rejeitadas`, `descartadas`), `status`, `venda`, `data_inicio`, `data_fim`, `busca` (número, chave ou `#id-da-venda`) |
| `GET` | `/notas-fiscais/contagem/` | Todos | Quantidade por situação (filtros de data) |
| `GET` | `/notas-fiscais/configuracao/` | Todos | Modo da integração (`simulado`, `homologacao` ou `producao`) |
| `POST` | `/notas-fiscais/{id}/transmitir/` | Todos | Envia ou reenvia uma nota pendente ou rejeitada |
| `POST` | `/notas-fiscais/transmitir-pendentes/` | Todos | Envia até 20 notas pendentes, das mais antigas para as mais novas |

A nota é criada e enviada automaticamente ao finalizar a venda. Detalhes em [Integração externa](../integracao/README.md).

### Relatórios

| Método | Rota | Perfil | Observações |
| --- | --- | --- | --- |
| `GET` | `/relatorios/estoque/` | Admin | Filtros: `busca`, `categoria`, `ativo`, `abaixo_minimo` |
| `GET` | `/relatorios/vendas/` | Admin | Período (`data_inicio`/`data_fim`, padrão hoje, no máximo 366 dias), `caixa`, `atendente`, `produto`, `status`. Traz totais, ticket médio, descontos, totais por forma, por produto e por dia, e a lista de vendas. |
| `GET` | `/relatorios/caixas/{id}/fechamento/` | Admin | Esperado × conferido × diferença por forma, e as movimentações |

Todos aceitam **`?formato=csv`**: separador `;`, UTF-8 com BOM (abre direto no Excel), valores em reais e proteção contra injeção de fórmulas.

### Usuários

| Método | Rota | Perfil | Observações |
| --- | --- | --- | --- |
| `GET` `POST` | `/usuarios/` | Admin | Filtros: `busca`, `perfil`, `ativo`. A senha segue as regras de validação do Django. |
| `GET` `PATCH` | `/usuarios/{id}/` | Admin | Sem `DELETE`: inative com `ativo=false`. O username não pode ser alterado. A loja nunca fica sem um administrador ativo (409 `ultimo_administrador`). |

### Fora de `/api/v1/`

| Método | Rota | Perfil | Observações |
| --- | --- | --- | --- |
| `GET` | `/health/` | Público | 200 `{"status": "ok", "banco": "ok"}` ou 503 se o banco não responde. Usado pelo health check do Render. |
| `GET` | `/api/schema/`, `/api/docs/`, `/api/redoc/` | Público | Schema OpenAPI, Swagger UI e ReDoc |

---

## Contrato da Fase 1

O [Contrato Inicial da API (PDF)](Contrato%20Inicial%20API%20-%20CentralBeer.pdf) registra o planejamento da Fase 1. A implementação mudou estes pontos:

| Fase 1 | Implementação |
| --- | --- |
| Autenticação `Authorization: Token` (e sessão na interface) | JWT `Authorization: Bearer` ([ADR-004](../decisoes-de-arquitetura.md#adr-004--autenticação-jwt-na-api-e-no-frontend)) |
| API inicialmente só de leitura | API completa (leitura e escrita), consumida pela própria interface ([ADR-001](../decisoes-de-arquitetura.md#adr-001--monólito-modular-com-frontend-spa-em-react)) |
| Sem documentação interativa | Swagger UI e ReDoc gerados pelo drf-spectacular |
| Até duas formas de pagamento, sem repetir | Pagamentos sem limite de formas, com repetição ([ADR-005](../decisoes-de-arquitetura.md#adr-005--pagamentos-sem-limite-de-formas-com-repetição)) |
| Sem emissão fiscal | Rotas de NFC-e ([ADR-006](../decisoes-de-arquitetura.md#adr-006--emissão-de-nfc-e-pela-focus-nfe)) |
| — | Desconto autorizado ([ADR-008](../decisoes-de-arquitetura.md#adr-008--desconto-com-autorização-assinada-de-administrador)), relatórios em CSV e gestão de usuários |
