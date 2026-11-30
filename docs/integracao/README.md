# Integração Externa — Focus NFe (NFC-e)

A integração externa do CentralBeer é a **emissão da NFC-e** (Nota Fiscal de Consumidor Eletrônica, modelo 65) pela API da [Focus NFe](https://focusnfe.com.br/doc/). A decisão e as alternativas estão no [ADR-006](../decisoes-de-arquitetura.md#adr-006--emissão-de-nfc-e-pela-focus-nfe).

> **Fase 1:** o [Plano de Integração Externa (PDF)](Plano%20de%20Integracao%20Externa%20-%20CentralBeer.pdf) descrevia uma consulta ao Open Food Facts para sugerir dados no cadastro de produtos. Essa integração foi **substituída** pela Focus NFe e não faz parte da implementação. O PDF foi mantido apenas como registro do planejamento.

---

## 1. Finalidade

Emitir a nota fiscal de cada venda finalizada no PDV, sem passo extra para o atendente, como nos sistemas de ponto de venda do varejo.

## 2. Fluxo

```text
PDV ──POST /vendas/──▶ finalizar_venda (transação única)
                           ├─ grava venda, itens, pagamentos e baixa de estoque
                           └─ preparar_nfce → NotaFiscal PENDENTE
                       commit
                           └─ transmitir_automaticamente ──HTTPS──▶ Focus NFe ──▶ SEFAZ
                                   ├─ autorizada → AUTORIZADA (chave, número, DANFE, QR Code)
                                   ├─ rejeitada  → REJEITADA (motivo da SEFAZ)
                                   └─ falha      → ERRO_COMUNICACAO (motivo) para reenvio
```

1. **Preparação:** dentro da transação da venda, é criada uma `NotaFiscal` *pendente*, com uma referência única (o `ref` usado pela Focus).
2. **Envio automático:** logo após o commit da venda, o sistema monta o JSON da NFC-e e o envia.
   - O JSON leva os itens da venda (preço e quantidade do snapshot, NCM, CFOP e ICMS) e os pagamentos.
   - O desconto é rateado entre os itens.
3. **Resultado:** a nota fica *autorizada* (com chave de 44 dígitos, número, série e links do DANFE e do QR Code), *rejeitada* (com o motivo da SEFAZ) ou com *erro de comunicação*, que aparece entre as pendentes para reenvio.
4. **Reenvio:** a tela **Notas fiscais** permite reenviar uma nota ou "Enviar pendentes" (até 20 por vez). Notas rejeitadas são reenviadas depois de corrigido o cadastro, por exemplo o NCM do produto.
5. **Cancelamento:** só junto com a venda e **em até 30 minutos após a autorização**. Uma nota que nunca foi autorizada é *descartada*.

### Situações da nota

| Situação | Significado |
| --- | --- |
| `PENDENTE` | Preparada, ainda não enviada ou à espera de reenvio |
| `PROCESSANDO` | Tentativa de envio em andamento |
| `ERRO_COMUNICACAO` | A última tentativa falhou sem resposta conclusiva (será consultada antes de reenviar) |
| `REJEITADA` | A SEFAZ recusou a nota; o motivo fica gravado |
| `AUTORIZADA` | Nota válida (no modo simulado, sem valor fiscal) |
| `CANCELADA` | Cancelada junto com a venda, dentro do prazo |
| `DESCARTADA` | A venda foi cancelada antes de a nota ser autorizada |

## 3. Tratamento de falhas

O princípio é: **a integração nunca impede nem desfaz uma venda.**

| Falha | Comportamento |
| --- | --- |
| Timeout ou erro de conexão | A nota vai para `ERRO_COMUNICACAO` (aba "Pendentes"). Na próxima tentativa, o sistema **consulta** a nota na Focus antes de reenviar, para não emitir em duplicidade. |
| HTTP 401/403 (token inválido) | `ERRO_COMUNICACAO`, com mensagem segura, sem expor o token |
| HTTP 429 (limite) ou 5xx | `ERRO_COMUNICACAO`; o envio em lote para na primeira falha de comunicação |
| Resposta inválida (não é JSON) | Tratada como falha de comunicação |
| Produto sem NCM | A venda é concluída; a nota fica pendente listando os produtos a corrigir |
| Focus não configurada | A nota fica pendente com o aviso (`focus_nfe_nao_configurada`) |
| Focus fora do ar no cancelamento | A venda **não** é cancelada (502), para não ficar com a nota autorizada e a venda cancelada |

### Transmissão em três fases

1. Valida a nota e reserva a tentativa com bloqueio da linha (`select_for_update`), evitando dois envios simultâneos da mesma nota.
2. Chama a Focus **sem transação aberta**, para não segurar bloqueios do banco durante a chamada HTTP.
3. Grava o resultado.

## 4. Configuração

| Variável | Descrição |
| --- | --- |
| `FOCUS_NFE_MODO` | `simulado` (padrão), `homologacao` ou `producao` |
| `FOCUS_NFE_TOKEN` | Token da empresa no painel da Focus (só homologação/produção) |
| `FOCUS_NFE_CNPJ_EMITENTE` | CNPJ do emitente |
| `FOCUS_NFE_TIMEOUT_CONEXAO` / `FOCUS_NFE_TIMEOUT_LEITURA` | Timeouts em segundos (padrão 3 e 20) |
| `FOCUS_NFE_CFOP`, `FOCUS_NFE_ICMS_SITUACAO_TRIBUTARIA`, `FOCUS_NFE_ICMS_ORIGEM` | Tributação padrão dos itens (padrão: 5102, 102 e 0 — Simples Nacional, revenda no estado). Deve ser ajustada com o contador da empresa. |

Credenciais ficam **somente** nas variáveis de ambiente (`.env` local ou painel do Render), nunca no repositório. O token é enviado por HTTP Basic, e os logs não o registram.

### Modo simulado

O ambiente publicado usa o modo **simulado**: as respostas da API são imitadas localmente, com chave de acesso de 44 dígitos e dígito verificador (módulo 11) válido, e o prazo de cancelamento é respeitado. O fluxo completo pode ser demonstrado, mas **as notas não têm valor fiscal**, e a interface avisa isso.

A emissão real exige empresa com **certificado digital A1, inscrição estadual e CSC** cadastrados na Focus NFe. Com esses dados, basta trocar `FOCUS_NFE_MODO` para `homologacao` (testes na SEFAZ) e depois para `producao`.

## 5. Implementação

| Arquivo | Conteúdo |
| --- | --- |
| `apps/integracoes/models.py` | `NotaFiscal` (`TB_NOTA_FISCAL`, um para um com a venda), situações, ambiente e prazo de cancelamento |
| `apps/integracoes/focus_nfe.py` | Montagem do JSON da NFC-e, rateio do desconto, cliente HTTP (`ClienteFocusNfe`) e provedor simulado |
| `apps/integracoes/services.py` | Preparar, transmitir (individual, automático e em lote) e cancelar |
| `apps/integracoes/views.py` | Rotas `/api/v1/notas-fiscais/` ([documentação da API](../api/README.md#notas-fiscais-nfc-e)) |
| `apps/integracoes/tests/` | Cliente com sessão HTTP falsa (erros, timeouts, JSON inválido) e fluxo completo com provedor falso |
| `frontend/src/pages/NotasFiscais.jsx` | Tela de notas por situação, com busca, período, reenvio e envio em lote |
