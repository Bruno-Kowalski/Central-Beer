# ADR-006 — Emissão de NFC-e pela Focus NFe

- **Situação:** aceita
- **Data:** 29/11/2026
- **Em relação à Fase 1:** substitui a integração com o Open Food Facts (Plano de Integração Externa, caso de uso UC13) e o item "sem emissão fiscal / sem integração com SEFAZ" das limitações

## Contexto

A Fase 1 previa consultar o Open Food Facts pelo código de barras para sugerir nome, marca e apresentação no cadastro de produtos. Era uma integração auxiliar, fora do fluxo principal de venda.

A equipe decidiu trocá-la por uma integração ligada ao fluxo central do sistema: a **emissão da nota fiscal do consumidor** a cada venda, como fazem os PDVs de mercado.

## Decisão

- Integrar com a API da **Focus NFe** para emitir **NFC-e (modelo 65)**. A NF-e (modelo 55) foi descartada porque exigiria cadastro de clientes, fora do escopo. O Open Food Facts **não** faz parte do projeto.
- **Fluxo automático:**
  - a nota é preparada na mesma transação da venda (situação *pendente*);
  - ela é enviada logo após o commit, sem ação do atendente;
  - o PDV não mostra nada sobre a nota.
- **A falha da integração nunca desfaz a venda.** A nota fica pendente, com o motivo, para reenvio individual ou em lote na tela **Notas fiscais**.
- **Transmissão em três fases:**
  1. reserva a tentativa com bloqueio da linha;
  2. chama a Focus **sem transação aberta**;
  3. grava o resultado.
- **Tentativa incerta:** se a resposta anterior se perdeu (timeout), o sistema **consulta** a nota antes de reenviar, para não emitir duas vezes.
- **Cancelamento:**
  - a nota autorizada só pode ser cancelada **até 30 minutos após a autorização**, e só junto com a venda;
  - o prazo é conferido no servidor antes de chamar a Focus;
  - nota nunca autorizada é *descartada* quando a venda é cancelada.
- **Modo simulado por padrão** (`FOCUS_NFE_MODO=simulado`): imita as respostas da API, com chave de acesso de 44 dígitos e dígito verificador válido, mas sem valor fiscal. A equipe não tem empresa com certificado digital A1, inscrição estadual e CSC. Os modos `homologacao` e `producao` usam o cliente HTTP real com `FOCUS_NFE_TOKEN` e `FOCUS_NFE_CNPJ_EMITENTE`, que ficam só nas variáveis de ambiente.
- O produto ganhou o campo **NCM** (8 dígitos). Produto sem NCM não bloqueia a venda: a nota fica pendente até o cadastro ser corrigido.

## Consequências

- Nova tabela `TB_NOTA_FISCAL` (um para um com a venda) e app `integracoes`, com o cliente HTTP isolado: timeouts, tradução de erros 401/403/429/5xx e logs sem o token.
- A disponibilidade do PDV não depende da Focus NFe.
- O ambiente publicado demonstra o fluxo completo, mas **as notas não têm validade fiscal** enquanto o modo for `simulado`; a interface avisa isso.

## Alternativas consideradas

- **Manter o Open Food Facts:** integração periférica, sem efeito no fluxo de venda.
- **NF-e (modelo 55):** exigiria cadastro de destinatários.
- **Webhook da Focus:** desnecessário, porque a NFC-e é autorizada de forma síncrona.
