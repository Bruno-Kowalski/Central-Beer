# ADR-008 — Desconto com autorização assinada de administrador

- **Situação:** aceita
- **Data:** 30/11/2026
- **Em relação à Fase 1:** funcionalidade nova (não prevista nos documentos da Fase 1)

## Contexto

O atendente não pode alterar o valor final da venda por conta própria. Mesmo assim, a loja precisa conceder descontos pontuais, por exemplo para um cliente fiel ou por avaria na embalagem, com o controle de um administrador.

A mesma necessidade de autorização já existia no cancelamento de venda, em que o atendente informa usuário e senha de um administrador.

## Decisão

- O desconto incide sobre o **total da venda**, em **R$** (centavos) ou em **%** (centésimos de ponto: `1000` = 10%, arredondado ao centavo mais próximo). O **motivo é obrigatório** e o desconto **nunca pode zerar a venda**.
- **Autorização em duas etapas:**
  1. `POST /api/v1/vendas/autorizar-desconto/` confere a senha do administrador **uma única vez** e devolve uma **autorização assinada** (`django.core.signing`). Ela vale 15 minutos e fica presa ao atendente e ao desconto exato (tipo, valor e motivo). Se quem pede é administrador, basta o motivo.
  2. Na finalização, o PDV envia `desconto: {tipo, valor, motivo, autorizacao}`. Qualquer alteração depois da autorização invalida a assinatura (403).
- A senha do administrador **não viaja de novo** na finalização, e a rota de autorização tem limite de 10 tentativas por minuto.
- A venda grava `subtotal_centavos`, `desconto_centavos`, `motivo_desconto` e o **administrador que autorizou**. Há `CheckConstraint`s no banco: `total = subtotal − desconto`, e todo desconto tem autorizador e motivo.
- O desconto só pode ser aplicado **antes de lançar os pagamentos**, para que "falta pagar" e troco já considerem o total final.
- Na NFC-e, o desconto é **rateado entre os itens** pelo método dos maiores restos, como a nota exige.

## Consequências

- Rastreabilidade completa: o detalhe da venda mostra subtotal, desconto, motivo e quem autorizou; o relatório de vendas soma os descontos do período.
- Vendas anteriores à mudança receberam `subtotal = total` e desconto zero (migration `vendas/0002`).
- Os cálculos do PDV (`utils/pdv.js`) replicam a regra do servidor só para a prévia; o servidor recalcula e decide.

## Alternativas consideradas

- **Enviar a senha do administrador junto com a venda:** a senha trafegaria a cada tentativa de finalização e ficaria mais tempo na memória do navegador.
- **Desconto livre para o atendente:** sem controle nem rastreabilidade.
