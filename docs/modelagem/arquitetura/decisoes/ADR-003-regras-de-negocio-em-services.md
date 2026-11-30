# ADR-003 — Regras de negócio centralizadas em `services.py`

- **Situação:** aceita
- **Data:** 29/11/2026
- **Em relação à Fase 1:** mantida ("compartilhar serviços de negócio entre interface e API", Documento de Arquitetura, seção 11.1)

## Contexto

Estoque, caixa e vendas têm regras que precisam valer de qualquer ponto de entrada: saldo nunca negativo, um caixa aberto por vez, total recalculado no servidor, cancelamento só com autorização. Espalhar essas regras por views, serializers ou signals tornaria difícil garantir que nenhuma operação as contorne.

## Decisão

Em cada app de domínio:

- `services.py` concentra as **operações de escrita e as regras de negócio**, com docstrings em português;
- `selectors.py` concentra as **consultas**;
- views e serializers apenas validam o formato da entrada, chamam o serviço e serializam a saída;
- não há regra de negócio em signals.

Os serviços levantam exceções próprias (`RegraNegocioError` → 400, `ConflitoError` → 409, `AutorizacaoNegadaError` → 403, `ServicoExternoError` → 502), que o tratador da API converte no formato `{detail, codigo, erros}`.

Exemplos: `estoque.services.aplicar_movimentacao` é o **único ponto que altera o saldo** de um produto; `vendas.services.finalizar_venda` executa a venda inteira numa única transação.

## Consequências

- Os testes exercitam as regras diretamente nos serviços e também pela API.
- Comandos de gerenciamento (`seed_demo`, `garantir_admin`) usam os mesmos serviços, então os dados de demonstração respeitam as mesmas regras.
- As views ficam curtas e uniformes, o que facilita documentar a API com o drf-spectacular.
