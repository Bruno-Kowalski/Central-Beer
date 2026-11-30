# ADR-005 — Pagamentos sem limite de formas, com repetição

- **Situação:** aceita
- **Data:** 29/11/2026
- **Em relação à Fase 1:** substitui o limite de "até duas formas" (README e Modelo de Dados) e de "até três formas" (Documento de Arquitetura), além da restrição `UQ(venda, forma)` do Modelo de Dados

## Contexto

Os documentos da Fase 1 eram divergentes sobre o pagamento dividido: o README e o Modelo de Dados falavam em até duas formas por venda; o Documento de Arquitetura, em até três. O Modelo de Dados também proibia repetir a forma na mesma venda (`UQ(venda, forma)`).

Na prática do balcão, é comum o cliente dividir o valor em **dois cartões de crédito**, ou pagar uma parte em dinheiro, outra em PIX e o restante no cartão.

## Decisão

- Uma venda aceita **quantos pagamentos forem necessários**, nas formas DINHEIRO, PIX, DÉBITO e CRÉDITO, **podendo repetir a forma**.
- A restrição `UQ(venda, forma)` foi removida. Um teto de sanidade (`MAX_PAGAMENTOS_POR_VENDA = 50`) evita requisições abusivas.
- O PDV mostra **"falta pagar"** e só libera "Finalizar" quando o saldo chega a zero. O backend recebe a lista completa na finalização e confere, na mesma transação, se a soma de `valor_aplicado_centavos` é igual ao total.
- O troco existe só em pagamentos em dinheiro: `troco = recebido − aplicado`. Cada pagamento em dinheiro tem o próprio troco. Também há `CheckConstraint` no banco para isso.

## Consequências

- O resumo e o fechamento do caixa somam os pagamentos por forma, então várias linhas da mesma forma não exigem tratamento especial.
- A tabela `TB_PAGAMENTO` passa a ter várias linhas por venda e forma; relatórios agregam por forma.
- A regra fica documentada neste ADR; os PDFs da Fase 1 (README antigo, Modelo de Dados e Documento de Arquitetura) foram mantidos como registro histórico.
