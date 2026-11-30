# Casos de Uso

Esta pasta reúne os artefatos relacionados aos casos de uso do projeto CentralBeer.

## Conteúdo

- especificações dos casos de uso;
- diagrama UML de casos de uso;
- arquivo editável do diagrama.

## Documentos

- [Casos de Uso - CentralBeer](https://github.com/Bruno-Kowalski/Central-Beer/blob/main/docs/modelagem/casos-de-uso/Casos%20de%20Uso%20-%20CentralBeer.pdf)
- [Diagrama UML - Casos de Uso](https://github.com/Bruno-Kowalski/Central-Beer/blob/main/docs/modelagem/casos-de-uso/Diagrama%20UML%20-%20Casos%20de%20Uso.pdf)
- [Arquivo editável do Diagrama UML - Casos de Uso](https://github.com/Bruno-Kowalski/Central-Beer/blob/main/docs/modelagem/casos-de-uso/Diagrama%20UML%20-%20Casos%20de%20Uso.drawio)

## Alterações na implementação (Fase 2)

- **UC13** passou de "Consultar dados de produto no Open Food Facts" para **"Emitir NFC-e (Focus NFe)"**. A integração com o Open Food Facts não faz parte da implementação ([ADR-006](../arquitetura/decisoes/ADR-006-integracao-focus-nfe.md)).
- **UC06 (Registrar venda)** ganhou o desconto autorizado por administrador ([ADR-008](../arquitetura/decisoes/ADR-008-desconto-autorizado.md)) e o pagamento dividido sem limite de formas ([ADR-005](../arquitetura/decisoes/ADR-005-pagamentos-multiplos.md)).
- **UC09 (Cancelar venda)** passou a cancelar ou descartar a NFC-e da venda. Uma nota autorizada só pode ser cancelada em até 30 minutos.

A relação atualizada entre casos de uso, componentes, endpoints e testes está na [Matriz de Rastreabilidade](../../rastreabilidade/matriz-de-rastreabilidade.md).
