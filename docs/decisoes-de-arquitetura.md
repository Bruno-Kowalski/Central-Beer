# Decisões de arquitetura (ADRs) — CentralBeer

Este documento registra as decisões de arquitetura do CentralBeer no formato ADR (*Architecture Decision Record*): contexto, decisão, consequências e alternativas consideradas.

O [Documento de Arquitetura](modelagem/arquitetura/Documento%20de%20Arquitetura%20-%20CentralBeer.pdf) da Fase 1 continua valendo como descrição do planejamento. Quando a implementação mudou uma decisão dele, o ADR correspondente indica o que foi **substituído**.

| ADR | Decisão | Situação | Em relação à Fase 1 |
| --- | --- | --- | --- |
| [ADR-001](#adr-001--monólito-modular-com-frontend-spa-em-react) | Monólito modular com frontend SPA em React | Aceita | Mantém o monólito; substitui Django Templates por React |
| [ADR-002](#adr-002--sqlite-no-desenvolvimento-e-postgresql-neon-em-produção) | SQLite no desenvolvimento e PostgreSQL (Neon) em produção | Aceita | Substitui "SQLite na primeira versão" |
| [ADR-003](#adr-003--regras-de-negócio-centralizadas-em-servicespy) | Regras de negócio centralizadas em `services.py` | Aceita | Mantida |
| [ADR-004](#adr-004--autenticação-jwt-na-api-e-no-frontend) | Autenticação JWT na API e no frontend | Aceita | Substitui sessão + CSRF na interface e token na API |
| [ADR-005](#adr-005--pagamentos-sem-limite-de-formas-com-repetição) | Pagamentos sem limite de formas, com repetição | Aceita | Substitui "até duas" / "até três" formas sem repetição |
| [ADR-006](#adr-006--emissão-de-nfc-e-pela-focus-nfe) | Emissão de NFC-e pela Focus NFe | Aceita | Substitui a integração com o Open Food Facts |
| [ADR-007](#adr-007--hospedagem-no-render-e-no-neon-com-docker) | Hospedagem no Render e no Neon com Docker | Aceita | Substitui o PythonAnywhere |
| [ADR-008](#adr-008--desconto-com-autorização-assinada-de-administrador) | Desconto com autorização assinada de administrador | Aceita | Funcionalidade nova |

---

## ADR-001 — Monólito modular com frontend SPA em React

- **Situação:** aceita
- **Data:** 29/11/2026
- **Em relação à Fase 1:** mantém o monólito modular; substitui a interface em Django Templates por uma SPA em React

### Contexto

O Documento de Arquitetura da Fase 1 previa um monólito Django com a interface renderizada por Django Templates e uma API REST separada, inicialmente só de leitura.

Na Fase 2, a autenticação da API passou a ser JWT ([ADR-004](#adr-004--autenticação-jwt-na-api-e-no-frontend)) e todas as operações (cadastros, vendas, caixa) precisavam estar disponíveis na API. Manter, ao mesmo tempo, telas em templates com sessão e uma API completa com JWT duplicaria validações e fluxos.

### Decisão

- O backend continua sendo **um único projeto Django** (monólito), dividido em apps por domínio: `core`, `usuarios`, `produtos`, `estoque`, `caixa`, `vendas`, `relatorios` e `integracoes`. Não há microsserviços, mensageria nem Redis.
- A interface é uma **SPA em React** (Vite, React Router, axios e Bootstrap) na pasta `frontend/`, que consome **somente a API REST**, como qualquer outro cliente.
- O estado do frontend usa apenas hooks nativos (`useState`, `useContext`), sem Redux.

### Consequências

- Uma única API serve a interface e consumidores externos: as regras ficam em um só lugar e a interface não tem acesso privilegiado.
- Frontend e backend são publicados separadamente (site estático + serviço web) e se comunicam por HTTPS com CORS restrito à origem do frontend.
- O frontend pode pré-calcular totais e troco para dar retorno imediato, mas **o servidor recalcula tudo** e é a fonte da verdade.
- Exige um processo de build (Node) a mais e a configuração de CORS.

### Alternativas consideradas

- **Django Templates + HTMX:** menos peças, mas exigiria uma segunda forma de autenticação (sessão) ao lado do JWT da API.
- **Microsserviços:** desproporcional ao escopo de uma loja com um caixa.

---

## ADR-002 — SQLite no desenvolvimento e PostgreSQL (Neon) em produção

- **Situação:** aceita
- **Data:** 29/11/2026
- **Em relação à Fase 1:** substitui "usar SQLite na primeira versão" (Documento de Arquitetura, seção 11.1)

### Contexto

A Fase 1 escolheu o SQLite pelo escopo pequeno (uma loja, um caixa) e por dispensar um servidor de banco. Na implementação, surgiram dois problemas:

1. **Hospedagem:** o plano gratuito do Render não tem disco persistente. Um arquivo SQLite seria apagado a cada deploy, reinício ou hibernação do serviço ([ADR-007](#adr-007--hospedagem-no-render-e-no-neon-com-docker)).
2. **Concorrência:** a finalização da venda bloqueia produtos e caixa com `SELECT ... FOR UPDATE` para impedir, por exemplo, que dois atendentes vendam a última unidade ao mesmo tempo. O SQLite não oferece esse bloqueio por linha.

### Decisão

- **Produção:** PostgreSQL 18 no plano gratuito do Neon (AWS us-east-1), informado por `DATABASE_URL` com SSL (`sslmode=require`). Usa-se a conexão direta, sem o *pooler*, que é suficiente para o volume do projeto.
- **Desenvolvimento:** SQLite continua como padrão (`DATABASE_URL=sqlite:///db.sqlite3`), para que o projeto rode sem instalar nada além do Python. O `docker-compose.yml` oferece um PostgreSQL local para quem quiser reproduzir a produção.
- O banco é configurado com `dj-database-url`, com `CONN_MAX_AGE` baixo e `conn_health_checks`, porque o Neon suspende o compute ocioso.
- As regras críticas também são garantidas no banco (`CheckConstraint` e `UniqueConstraint`), não só no código.

### Consequências

- O código não usa recursos exclusivos de um dos bancos; a mesma suíte roda nos dois.
- Os testes de concorrência real (última unidade, *lost update*, `operacao_uid` simultâneo, dois caixas abertos) só rodam no PostgreSQL. No SQLite eles são pulados; **o CI roda a suíte inteira em PostgreSQL 18**, a mesma versão da produção.
- O primeiro acesso depois de um período sem uso é mais lento (o compute do Neon acorda). O `entrypoint.sh` tenta o `migrate` algumas vezes antes de desistir.

### Alternativas consideradas

- **SQLite em produção:** inviável sem disco persistente e sem bloqueio por linha.
- **Banco gerenciado do Render:** o plano gratuito expira após um período; o Neon gratuito não expira.

---

## ADR-003 — Regras de negócio centralizadas em `services.py`

- **Situação:** aceita
- **Data:** 29/11/2026
- **Em relação à Fase 1:** mantida ("compartilhar serviços de negócio entre interface e API", Documento de Arquitetura, seção 11.1)

### Contexto

Estoque, caixa e vendas têm regras que precisam valer de qualquer ponto de entrada: saldo nunca negativo, um caixa aberto por vez, total recalculado no servidor, cancelamento só com autorização. Espalhar essas regras por views, serializers ou signals tornaria difícil garantir que nenhuma operação as contorne.

### Decisão

Em cada app de domínio:

- `services.py` concentra as **operações de escrita e as regras de negócio**, com docstrings em português;
- `selectors.py` concentra as **consultas**;
- views e serializers apenas validam o formato da entrada, chamam o serviço e serializam a saída;
- não há regra de negócio em signals.

Os serviços levantam exceções próprias (`RegraNegocioError` → 400, `ConflitoError` → 409, `AutorizacaoNegadaError` → 403, `ServicoExternoError` → 502), que o tratador da API converte no formato `{detail, codigo, erros}`.

Exemplos: `estoque.services.aplicar_movimentacao` é o **único ponto que altera o saldo** de um produto; `vendas.services.finalizar_venda` executa a venda inteira numa única transação.

### Consequências

- Os testes exercitam as regras diretamente nos serviços e também pela API.
- Comandos de gerenciamento (`seed_demo`, `garantir_admin`) usam os mesmos serviços, então os dados de demonstração respeitam as mesmas regras.
- As views ficam curtas e uniformes, o que facilita documentar a API com o drf-spectacular.

---

## ADR-004 — Autenticação JWT na API e no frontend

- **Situação:** aceita
- **Data:** 29/11/2026
- **Em relação à Fase 1:** substitui a autenticação por sessão + CSRF na interface web e por `Authorization: Token` na API (Documento de Arquitetura e Contrato Inicial da API)

### Contexto

A Fase 1 previa duas formas de autenticação: sessão do Django, protegida por CSRF, na interface web, e token simples do DRF para consumidores externos da API.

Na Fase 2, o professor passou a exigir **autenticação JWT** na API. Como a interface virou uma SPA que consome a mesma API ([ADR-001](#adr-001--monólito-modular-com-frontend-spa-em-react)), uma única forma de autenticação passou a atender os dois casos.

### Decisão

Usar o **djangorestframework-simplejwt**, com a blacklist de tokens habilitada.

| Item | Configuração |
| --- | --- |
| Login | `POST /api/v1/auth/login/` devolve `access`, `refresh` e os dados do usuário. As claims incluem `nome` e `perfil`. |
| Token de acesso | 30 minutos, enviado em `Authorization: Bearer <access>` |
| Token de renovação | 1 dia, com **rotação**: cada `refresh` gera um novo par e coloca o anterior na blacklist |
| Logout | `POST /api/v1/auth/logout/` coloca o refresh na blacklist. A rota é pública (basta o refresh), para que um access vencido não impeça o logout. |
| Usuário inativo | Não consegue entrar. Inativar o usuário ou trocar a senha revoga todos os refresh tokens dele. |
| Força bruta | Limite de 10 tentativas por minuto no login e nas rotas que conferem a senha de um administrador |
| Assinatura | HS256, com `JWT_SIGNING_KEY` (ou, na falta dela, a `DJANGO_SECRET_KEY`). Em produção, o servidor não inicia se a chave tiver menos de 32 bytes. |
| Swagger | Esquema Bearer; o botão **Authorize** aceita o token de acesso |

#### Armazenamento no frontend

- O **token de acesso fica só em memória**, numa variável do módulo do cliente HTTP. Ele some ao recarregar a página.
- O **refresh token fica no `localStorage`** (`centralbeer.refresh`), para manter a sessão ao recarregar a página ou abrir outra aba.
- O cliente axios renova o access ao receber 401, com **uma única renovação compartilhada** por várias requisições simultâneas. Ele também trata o caso de outra aba ter rotacionado o token. O logout é sincronizado entre abas.

### Consequências e trade-off do `localStorage`

O `localStorage` pode ser lido por qualquer script que rode na página. Se o site sofresse um ataque de XSS, o refresh token poderia ser roubado. A alternativa mais segura seria um cookie `HttpOnly`, que o JavaScript não consegue ler. Ela foi descartada nesta versão por dois motivos:

1. **Domínios diferentes:** frontend (`centralbeer.onrender.com`) e API (`centralbeer-api.onrender.com`) são subdomínios de `onrender.com`, que está na *Public Suffix List*. Para o navegador, eles são **sites diferentes**. O cookie teria de ser `SameSite=None` (de terceiros), o que os navegadores bloqueiam cada vez mais, e a API precisaria voltar a usar proteção CSRF.
2. **Escopo acadêmico:** o JWT foi exigido para a API, e a solução com `localStorage` é a forma mais simples e comum de usá-lo numa SPA.

Mitigações adotadas:

- **Content-Security-Policy** no frontend com `script-src 'self'`: nenhum script inline ou de outro domínio é executado;
- o React escapa todo o conteúdo exibido, e o código não usa `dangerouslySetInnerHTML`, `innerHTML` nem `eval`;
- o access fica só em memória e dura 30 minutos;
- o refresh dura 1 dia e é rotacionado: um token roubado e já usado pelo usuário legítimo deixa de funcionar;
- o logout e a inativação do usuário revogam os tokens no servidor.

**Quando revisar:** se front e API passarem a usar o mesmo domínio (por exemplo, `app.exemplo.com` e `api.exemplo.com`), mover o refresh token para um cookie `HttpOnly; Secure; SameSite=Strict`.

### Alternativas consideradas

- **Sessão do Django + CSRF:** não atende à exigência de JWT para a API.
- **Token simples do DRF (`TokenAuthentication`):** não expira sozinho e também não atende à exigência.
- **Refresh em cookie `HttpOnly`:** mais seguro contra XSS, mas inviável com front e API em sites diferentes (ver acima).

---

## ADR-005 — Pagamentos sem limite de formas, com repetição

- **Situação:** aceita
- **Data:** 29/11/2026
- **Em relação à Fase 1:** substitui o limite de "até duas formas" (README e Modelo de Dados) e de "até três formas" (Documento de Arquitetura), além da restrição `UQ(venda, forma)` do Modelo de Dados

### Contexto

Os documentos da Fase 1 eram divergentes sobre o pagamento dividido: o README e o Modelo de Dados falavam em até duas formas por venda; o Documento de Arquitetura, em até três. O Modelo de Dados também proibia repetir a forma na mesma venda (`UQ(venda, forma)`).

Na prática do balcão, é comum o cliente dividir o valor em **dois cartões de crédito**, ou pagar uma parte em dinheiro, outra em PIX e o restante no cartão.

### Decisão

- Uma venda aceita **quantos pagamentos forem necessários**, nas formas DINHEIRO, PIX, DÉBITO e CRÉDITO, **podendo repetir a forma**.
- A restrição `UQ(venda, forma)` foi removida. Um teto de sanidade (`MAX_PAGAMENTOS_POR_VENDA = 50`) evita requisições abusivas.
- O PDV mostra **"falta pagar"** e só libera "Finalizar" quando o saldo chega a zero. O backend recebe a lista completa na finalização e confere, na mesma transação, se a soma de `valor_aplicado_centavos` é igual ao total.
- O troco existe só em pagamentos em dinheiro: `troco = recebido − aplicado`. Cada pagamento em dinheiro tem o próprio troco. Também há `CheckConstraint` no banco para isso.

### Consequências

- O resumo e o fechamento do caixa somam os pagamentos por forma, então várias linhas da mesma forma não exigem tratamento especial.
- A tabela `TB_PAGAMENTO` passa a ter várias linhas por venda e forma; relatórios agregam por forma.
- A regra fica documentada neste ADR; os PDFs da Fase 1 (README antigo, Modelo de Dados e Documento de Arquitetura) foram mantidos como registro histórico.

---

## ADR-006 — Emissão de NFC-e pela Focus NFe

- **Situação:** aceita
- **Data:** 29/11/2026
- **Em relação à Fase 1:** substitui a integração com o Open Food Facts (Plano de Integração Externa, caso de uso UC13) e o item "sem emissão fiscal / sem integração com SEFAZ" das limitações

### Contexto

A Fase 1 previa consultar o Open Food Facts pelo código de barras para sugerir nome, marca e apresentação no cadastro de produtos. Era uma integração auxiliar, fora do fluxo principal de venda.

A equipe decidiu trocá-la por uma integração ligada ao fluxo central do sistema: a **emissão da nota fiscal do consumidor** a cada venda, como fazem os PDVs de mercado.

### Decisão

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

### Consequências

- Nova tabela `TB_NOTA_FISCAL` (um para um com a venda) e app `integracoes`, com o cliente HTTP isolado: timeouts, tradução de erros 401/403/429/5xx e logs sem o token.
- A disponibilidade do PDV não depende da Focus NFe.
- O ambiente publicado demonstra o fluxo completo, mas **as notas não têm validade fiscal** enquanto o modo for `simulado`; a interface avisa isso.

### Alternativas consideradas

- **Manter o Open Food Facts:** integração periférica, sem efeito no fluxo de venda.
- **NF-e (modelo 55):** exigiria cadastro de destinatários.
- **Webhook da Focus:** desnecessário, porque a NFC-e é autorizada de forma síncrona.

---

## ADR-007 — Hospedagem no Render e no Neon com Docker

- **Situação:** aceita
- **Data:** 30/11/2026
- **Em relação à Fase 1:** substitui a publicação no PythonAnywhere com promoção manual

### Contexto

O projeto precisa ficar publicado na Internet **sem custo**. A Fase 1 previa o PythonAnywhere. Na Fase 2, a entrega foi definida para o **plano gratuito do Render** (aplicação) e do **Neon** (PostgreSQL).

O plano gratuito impõe limitações que afetam o código:

- não há comando de pré-deploy nem shell;
- não há disco persistente;
- a memória é de cerca de 512 MB;
- o serviço hiberna após cerca de 15 minutos sem acesso.

### Decisão

| Componente | Serviço | Como |
| --- | --- | --- |
| Backend | Render Web Service, `runtime: docker`, `plan: free`, região `virginia` | Imagem do `Dockerfile` (python:3.12-slim, usuário sem root, `collectstatic` no build) e Gunicorn com 2 workers |
| Frontend | Render Static Site | `npm ci && npm run build`, rewrite `/*` → `/index.html` e cabeçalhos de segurança (CSP, `X-Frame-Options`, `nosniff`) |
| Banco | Neon gratuito, AWS us-east-1 | PostgreSQL 18 via `DATABASE_URL` ([ADR-002](#adr-002--sqlite-no-desenvolvimento-e-postgresql-neon-em-produção)) |

- Tudo é descrito no `render.yaml` (Blueprint). Segredos gerados pelo Render (`generateValue`) ou informados no painel (`sync: false`) nunca vão para o repositório.
- Sem pré-deploy e sem shell, o **`entrypoint.sh`** roda a cada início do container, com passos idempotentes:
  1. `migrate`, com novas tentativas;
  2. `flushexpiredtokens`;
  3. `garantir_admin`, que cria o administrador inicial a partir de variáveis de ambiente só se ele não existir;
  4. `seed_demo`, opcional;
  5. Gunicorn.
- Os arquivos estáticos do Django (admin e Swagger) são servidos pelo **WhiteNoise**; não há upload de arquivos.
- Com **`autoDeployTrigger: checksPass`**, o Render só publica depois que o CI do GitHub Actions passa.
- O frontend usa timeout de 60 s e avisa "servidor acordando" na tela de login, por causa da hibernação.

### Consequências

- O mesmo `Dockerfile` serve para produção, para o `docker-compose.yml` local e para o CI, o que reduz diferenças entre ambientes.
- O primeiro acesso depois da hibernação leva até cerca de 1 minuto.
- O `entrypoint.sh` precisa ter finais de linha LF (fixado no `.gitattributes`), porque o repositório é editado no Windows.

### Alternativas consideradas

- **PythonAnywhere:** sem Docker no plano gratuito e com publicação manual.
- **Banco do Render:** o plano gratuito expira; o Neon gratuito não expira.

---

## ADR-008 — Desconto com autorização assinada de administrador

- **Situação:** aceita
- **Data:** 30/11/2026
- **Em relação à Fase 1:** funcionalidade nova (não prevista nos documentos da Fase 1)

### Contexto

O atendente não pode alterar o valor final da venda por conta própria. Mesmo assim, a loja precisa conceder descontos pontuais, por exemplo para um cliente fiel ou por avaria na embalagem, com o controle de um administrador.

A mesma necessidade de autorização já existia no cancelamento de venda, em que o atendente informa usuário e senha de um administrador.

### Decisão

- O desconto incide sobre o **total da venda**, em **R$** (centavos) ou em **%** (centésimos de ponto: `1000` = 10%, arredondado ao centavo mais próximo). O **motivo é obrigatório** e o desconto **nunca pode zerar a venda**.
- **Autorização em duas etapas:**
  1. `POST /api/v1/vendas/autorizar-desconto/` confere a senha do administrador **uma única vez** e devolve uma **autorização assinada** (`django.core.signing`). Ela vale 15 minutos e fica presa ao atendente e ao desconto exato (tipo, valor e motivo). Se quem pede é administrador, basta o motivo.
  2. Na finalização, o PDV envia `desconto: {tipo, valor, motivo, autorizacao}`. Qualquer alteração depois da autorização invalida a assinatura (403).
- A senha do administrador **não viaja de novo** na finalização, e a rota de autorização tem limite de 10 tentativas por minuto.
- A venda grava `subtotal_centavos`, `desconto_centavos`, `motivo_desconto` e o **administrador que autorizou**. Há `CheckConstraint`s no banco: `total = subtotal − desconto`, e todo desconto tem autorizador e motivo.
- O desconto só pode ser aplicado **antes de lançar os pagamentos**, para que "falta pagar" e troco já considerem o total final.
- Na NFC-e, o desconto é **rateado entre os itens** pelo método dos maiores restos, como a nota exige.

### Consequências

- Rastreabilidade completa: o detalhe da venda mostra subtotal, desconto, motivo e quem autorizou; o relatório de vendas soma os descontos do período.
- Vendas anteriores à mudança receberam `subtotal = total` e desconto zero (migration `vendas/0002`).
- Os cálculos do PDV (`utils/pdv.js`) replicam a regra do servidor só para a prévia; o servidor recalcula e decide.

### Alternativas consideradas

- **Enviar a senha do administrador junto com a venda:** a senha trafegaria a cada tentativa de finalização e ficaria mais tempo na memória do navegador.
- **Desconto livre para o atendente:** sem controle nem rastreabilidade.
