<p align="center">
  <img src="frontend/public/logo.png" alt="Logo CentralBeer" width="220">
</p>

<h1 align="center">CentralBeer</h1>

<p align="center">
  <strong>Gestão de estoque, vendas e caixa para distribuidoras de bebidas.</strong>
</p>

<p align="center">
  <a href="https://github.com/Bruno-Kowalski/Central-Beer/actions/workflows/ci.yml"><img src="https://github.com/Bruno-Kowalski/Central-Beer/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/status-Fase_2_publicada-F5B82E" alt="Status">
  <img src="https://img.shields.io/badge/versão-1.0.0-171717" alt="Versão">
  <img src="https://img.shields.io/badge/Python-3.12-blue" alt="Python">
  <img src="https://img.shields.io/badge/Django-5.2_LTS-darkgreen" alt="Django">
  <img src="https://img.shields.io/badge/React-19-61DAFB" alt="React">
  <img src="https://img.shields.io/badge/PostgreSQL-18-336791" alt="PostgreSQL">
</p>

---

**Instituição:** CEUB  
**Curso:** Análise e Desenvolvimento de Sistemas  
**Disciplina:** Desenvolvimento Web  
**Turma / Semestre:** Turma A / 2026.2  
**Professor(a):** Felippe Pires Ferreira  / William Ribeiro da Silva 
**Status do projeto:** Fase 2 — aplicação implementada, testada e publicada

| Ambiente | Endereço |
| --- | --- |
| Aplicação (frontend) | https://centralbeer.onrender.com |
| API REST | https://centralbeer-api.onrender.com/api/v1/ |
| Swagger UI | https://centralbeer-api.onrender.com/api/docs/ |
| ReDoc | https://centralbeer-api.onrender.com/api/redoc/ |
| Health check | https://centralbeer-api.onrender.com/health/ |

> A hospedagem usa o plano gratuito do Render: depois de cerca de 15 minutos sem acesso, o servidor hiberna e o primeiro acesso seguinte pode levar até 1 minuto. A tela de login avisa enquanto o servidor acorda.

---

## Sumário

- [1. Descrição do projeto](#1-descrição-do-projeto)
- [2. Funcionalidades](#2-funcionalidades)
- [3. Protótipos e identidade visual](#3-protótipos-e-identidade-visual)
- [4. Tecnologias utilizadas](#4-tecnologias-utilizadas)
- [5. Arquitetura](#5-arquitetura)
- [6. API REST, autenticação JWT e Swagger](#6-api-rest-autenticação-jwt-e-swagger)
- [7. Integração externa: Focus NFe (NFC-e)](#7-integração-externa-focus-nfe-nfc-e)
- [8. Documentação](#8-documentação)
- [9. Organização dos diretórios](#9-organização-dos-diretórios)
- [10. Participantes](#10-participantes)
- [11. Como executar](#11-como-executar)
- [12. Configuração](#12-configuração)
- [13. Testes e qualidade](#13-testes-e-qualidade)
- [14. Publicação (deploy)](#14-publicação-deploy)
- [15. Uso de inteligência artificial](#15-uso-de-inteligência-artificial)
- [16. Contribuição e fluxo de trabalho](#16-contribuição-e-fluxo-de-trabalho)
- [17. Histórico de versões](#17-histórico-de-versões)
- [18. Limitações e próximos passos](#18-limitações-e-próximos-passos)
- [19. Licença, referências e contato](#19-licença-referências-e-contato)

---

## 1. Descrição do projeto

O CentralBeer é uma aplicação web para a gestão de distribuidoras de bebidas. Ele centraliza estoque, vendas e caixa, reduzindo controles manuais e facilitando a consulta das informações durante o atendimento.

O sistema reúne cadastro de produtos, entrada de mercadorias, controle de estoque, ponto de venda (PDV), operação de caixa, relatórios e emissão de NFC-e. Ao finalizar uma venda, os pagamentos são registrados, as quantidades vendidas são descontadas do estoque e a nota fiscal do consumidor é preparada e enviada automaticamente.

Os recebimentos podem ser registrados em dinheiro, PIX, débito e crédito, **em quantos pagamentos forem necessários, inclusive repetindo a forma** (por exemplo, dois cartões de crédito). O troco é calculado para pagamentos em dinheiro.

O estoque é controlado em unidades. Entradas e vendas também podem usar caixas fechadas, convertidas de acordo com a quantidade de unidades por caixa definida no cadastro do produto.

A versão atual atende um único estabelecimento e permite apenas um caixa aberto por vez.

### Objetivos

**Objetivo geral:** desenvolver uma aplicação web para organizar o estoque, as vendas e o caixa de uma distribuidora de bebidas.

**Objetivos específicos:**

- centralizar o cadastro e a busca de produtos;
- registrar entradas e saídas com histórico de movimentações;
- permitir operações por unidade ou caixa fechada, com conversão automática;
- atualizar o estoque ao finalizar ou cancelar vendas;
- registrar pagamentos divididos em várias formas por venda;
- controlar abertura, retiradas, reforços e fechamento de caixa;
- apresentar relatórios de estoque, vendas e fechamento, com exportação CSV;
- disponibilizar as operações por uma API REST autenticada com JWT e documentada com Swagger;
- emitir a NFC-e das vendas por meio de uma API externa (Focus NFe).

### Público-alvo

- proprietários e administradores de distribuidoras de bebidas;
- atendentes responsáveis pelas vendas e pela operação do caixa.

---

## 2. Funcionalidades

| Funcionalidade | Descrição | Perfil | Status |
| --- | --- | --- | --- |
| Autenticação | Login e logout com JWT, renovação automática da sessão e perfis Administrador e Atendente. | Todos | Implementada |
| Visão geral | Indicadores do caixa atual, vendas do dia, estoque baixo e alerta de NFC-e pendentes. | Todos | Implementada |
| Cadastro de produtos | Cadastro, consulta, edição, inativação e exclusão quando não há histórico. Código interno, código de barras e NCM. | Admin (escrita) | Implementada |
| Categorias | Cadastro, renomeação, inativação e exclusão de categorias. | Admin (escrita) | Implementada |
| Busca de produtos | Pesquisa por nome, marca, código interno e código de barras, com filtros de categoria, situação e estoque baixo. | Todos | Implementada |
| Conversão de embalagens | Quantidade de unidades por caixa no cadastro; venda e entrada por unidade ou caixa. | — | Implementada |
| Entrada de mercadorias | Entrada por unidade ou caixa, convertida para unidades. | Admin | Implementada |
| Ajuste de estoque | Ajustes positivos e negativos com motivo obrigatório; o saldo nunca fica negativo. | Admin | Implementada |
| Consulta de estoque | Saldos em unidades e caixas, destaque para o que está no mínimo ou abaixo e histórico filtrável. | Todos (histórico: Admin) | Implementada |
| Ponto de venda (PDV) | Carrinho por unidade ou caixa, leitor de código de barras e atalhos de teclado (F2 a F10, Esc). | Todos | Implementada |
| Pagamento dividido | Dinheiro, PIX, débito e crédito, em quantos pagamentos forem necessários, com troco em dinheiro. | Todos | Implementada |
| Desconto autorizado | Desconto em R$ ou % sobre o total, com motivo e senha de um administrador. | Todos (autorização: Admin) | Implementada |
| Baixa automática | Venda, itens, pagamentos e baixa de estoque gravados numa única transação. | — | Implementada |
| Abertura de caixa | Registro do operador, horário e valor inicial; apenas um caixa aberto por vez. | Todos | Implementada |
| Retiradas e reforços | Movimentações de caixa com valor, responsável e motivo. | Todos | Implementada |
| Fechamento de caixa | Conferência de esperado × conferido × diferença por forma de pagamento. | Todos | Implementada |
| Cancelamento de venda | Cancelamento integral com autorização de administrador, estorno do estoque e da NFC-e. | Autorização: Admin | Implementada |
| NFC-e | Emissão automática após a venda, tela de notas por situação, reenvio e cancelamento em até 30 minutos. | Todos | Implementada (modo simulado) |
| Relatórios | Estoque, vendas e fechamento de caixa, com filtros e exportação CSV. | Admin | Implementada |
| Usuários | Criação, edição e inativação de contas; a loja nunca fica sem administrador ativo. | Admin | Implementada |
| API REST | Todas as operações acima expostas em `/api/v1/`, com JWT e Swagger. | Conforme o perfil | Implementada |

As permissões são sempre validadas no servidor; a interface apenas esconde o que o perfil não pode usar.

### Requisitos não funcionais

- **Segurança:** autenticação JWT com rotação e revogação de tokens, autorização no servidor, HTTPS obrigatório em produção (HSTS), CORS restrito ao frontend, CSP no frontend, limite de tentativas no login e nas autorizações de administrador, e segredos fora do repositório.
- **Integridade:** venda, pagamentos e movimentações gravados numa única transação, com bloqueio de linhas (`select_for_update`), idempotência por `operacao_uid` e restrições (`CHECK`/`UNIQUE`) no próprio banco.
- **Rastreabilidade:** operações relevantes registram responsável, data, horário e motivo. Vendas e produtos com histórico nunca são apagados.
- **Usabilidade:** interface em português, responsiva a partir de 360 px, com mensagens claras e atalhos de teclado no PDV.
- **Disponibilidade:** aplicação publicada na Internet (Render + Neon); a falha da integração fiscal nunca impede a venda.
- **Manutenibilidade:** monólito modular com regras de negócio centralizadas em serviços, testes automatizados e CI.

---

## 3. Protótipos e identidade visual

A identidade visual do CentralBeer utiliza como principal elemento gráfico uma abelha coroada associada ao nome da aplicação.

A documentação completa dos protótipos e da identidade visual está disponível em:

- [Protótipos e Identidade Visual](docs/prototipos/Prototipos%20e%20Identidade%20-%20CentralBeer.pdf)

### Paleta de cores

| Cor | Código | Aplicação |
| --- | --- | --- |
| Preto profundo | `#0B0B0B` | Fundo principal e tela de login |
| Grafite | `#171717` | Menu, cabeçalho e cartões |
| Cinza escuro | `#232323` | Campos e áreas secundárias |
| Cinza de borda | `#3A3A3A` | Separadores e bordas |
| Dourado principal | `#F5B82E` | Botões e elementos de destaque |
| Dourado claro | `#FFD875` | Destaques secundários |
| Branco quente | `#F5F2E9` | Textos principais |
| Cinza claro | `#B8B8B8` | Textos secundários |
| Verde | `#4ADE80` | Confirmações e situações regulares |
| Vermelho | `#F87171` | Erros, cancelamentos e alertas |

### Tipografia

- Arial como fonte principal da interface;
- Helvetica e sans-serif como alternativas;
- títulos e valores importantes em negrito.

### Estilo da interface

- tema escuro com elementos dourados (Bootstrap 5.3 com as cores da marca);
- menu lateral que vira gaveta em telas menores;
- destaque para total da venda, troco e diferenças de fechamento;
- mensagens de erro e sucesso sempre acompanhadas de texto;
- interface responsiva para computador e dispositivos móveis.

---

## 4. Tecnologias utilizadas

| Camada | Tecnologia | Versão |
| --- | --- | --- |
| Linguagem (backend) | Python | 3.12 |
| Backend | Django | 5.2 LTS |
| API REST | Django REST Framework | 3.18 |
| Autenticação | djangorestframework-simplejwt (com blacklist) | 5.5 |
| Documentação da API | drf-spectacular (OpenAPI 3, Swagger UI e ReDoc) + drf-spectacular-sidecar (arquivos servidos pelo backend, sem CDN) | 0.30 |
| Filtros e CORS | django-filter e django-cors-headers | — |
| Frontend | React + Vite (SPA), React Router, axios | React 19, Vite 8 |
| Estilos | Bootstrap | 5.3 |
| Banco de dados | SQLite (desenvolvimento) e PostgreSQL (produção, Neon) | PostgreSQL 18 |
| Integração externa | Focus NFe (NFC-e), via `requests` | — |
| Servidor | Gunicorn + WhiteNoise | — |
| Infraestrutura | Docker, Render (plano gratuito) e Neon (plano gratuito) | — |
| CI | GitHub Actions | — |
| Testes | Django TestCase, APITestCase e TransactionTestCase | — |
| Segurança | Bandit, pip-audit e `check --deploy` (CI); OWASP ZAP | — |
| Lint do frontend | oxlint | — |
| Testes do frontend | Vitest + Testing Library (jsdom) | Vitest 5 |
| Modelagem | diagrams.net / draw.io e MySQL Workbench | — |

---

## 5. Arquitetura

O CentralBeer é um **monólito modular**: um único backend Django, organizado em apps por domínio, consumido por uma SPA em React.

```text
[Navegador]  React (SPA)  ──HTTPS + JWT──▶  Django REST Framework  ──▶  PostgreSQL (Neon)
 Render Static Site                          Render Web Service (Docker)        │
                                                    │                           │
                                                    └──HTTPS──▶ Focus NFe (NFC-e)
```

### Módulos do backend (`apps/`)

| App | Responsabilidade |
| --- | --- |
| `core` | Paginação, erros padronizados, permissões, health check e comandos `seed_demo` e `garantir_admin` |
| `usuarios` | Usuário customizado, autenticação JWT e gestão de usuários |
| `produtos` | Categorias e produtos |
| `estoque` | Movimentações (entrada, ajuste, venda, estorno) — único ponto que altera o saldo |
| `caixa` | Abertura, retiradas, reforços, resumo e fechamento com conferência |
| `vendas` | Finalização transacional, desconto autorizado e cancelamento com estorno |
| `relatorios` | Consultas agregadas e exportação CSV |
| `integracoes` | Cliente da Focus NFe e ciclo de vida da NFC-e |

Em cada app, as **regras de negócio ficam em `services.py`**. Views e serializers apenas validam a entrada, chamam o serviço e serializam a saída. As consultas ficam em `selectors.py`.

### Decisões principais

- monólito modular com SPA React consumindo a API REST;
- API REST completa (leitura e escrita) autenticada com JWT;
- dinheiro sempre em centavos inteiros (nunca `float`) e estoque sempre em unidades inteiras;
- finalização de venda numa única transação, com produtos e caixa bloqueados (`select_for_update`, ordenados por id para evitar deadlock);
- idempotência da venda por `operacao_uid` gerado no frontend a cada tentativa;
- histórico preservado: preço e fator de conversão copiados para o item da venda, produtos com histórico são inativados e vendas nunca são apagadas;
- um único caixa aberto, garantido por índice único parcial no banco;
- integração fiscal fora da transação da venda: a falha da Focus NFe nunca desfaz uma venda.

As decisões estão registradas como ADRs em [`docs/modelagem/arquitetura/decisoes/`](docs/decisoes-de-arquitetura.md).

---

## 6. API REST, autenticação JWT e Swagger

- Base: `/api/v1/`, JSON, datas em ISO 8601 com fuso, valores monetários em centavos inteiros (campos `_centavos`).
- Listas paginadas com 20 itens: `{"count", "page", "page_size", "next", "previous", "results"}`.
- Erros padronizados: `{"detail": "mensagem", "codigo": "estoque_insuficiente", "erros": {...}}`.
- Limites de requisição: 1000/hora por usuário, 30/minuto anônimo e 10/minuto no login e nas autorizações de administrador.

### Autenticação JWT

| Método | Rota | Descrição |
| --- | --- | --- |
| `POST` | `/api/v1/auth/login/` | `{username, password}` → `{access, refresh, usuario}` |
| `POST` | `/api/v1/auth/refresh/` | `{refresh}` → `{access, refresh}` (o refresh antigo é revogado) |
| `POST` | `/api/v1/auth/logout/` | `{refresh}` → revoga o refresh token (205) |
| `POST` | `/api/v1/auth/verify/` | valida um token |
| `GET` | `/api/v1/auth/me/` | dados do usuário logado |

O token de acesso vale 30 minutos e o de renovação, 1 dia (com rotação e blacklist). Envie o token no cabeçalho `Authorization: Bearer <access>`:

```bash
curl -X POST https://centralbeer-api.onrender.com/api/v1/auth/login/ \
     -H "Content-Type: application/json" \
     -d '{"username": "seu-usuario", "password": "sua-senha"}'

curl https://centralbeer-api.onrender.com/api/v1/produtos/?busca=pilsen \
     -H "Authorization: Bearer <access>"
```

### Swagger

A documentação interativa está em **`/api/docs/`** (Swagger UI) e **`/api/redoc/`** (ReDoc); o schema OpenAPI 3 está em `/api/schema/`. Para testar rotas protegidas no Swagger: faça `POST /api/v1/auth/login/`, copie o `access` e clique em **Authorize**.

A lista completa de endpoints, perfis e exemplos está em [docs/api/README.md](docs/api/README.md).

---

## 7. Integração externa: Focus NFe (NFC-e)

A integração externa é a emissão da **NFC-e (modelo 65)** pela API da [Focus NFe](https://focusnfe.com.br/doc/), seguindo o fluxo de PDVs de mercado:

1. ao **finalizar a venda**, a nota é preparada na mesma transação (situação *pendente*);
2. logo após a gravação, ela é **enviada automaticamente à SEFAZ** — o atendente não precisa fazer nada;
3. a tela **Notas fiscais** mostra as notas por situação (pendentes, autorizadas, canceladas, rejeitadas, descartadas), com busca, período, reenvio individual e envio em lote;
4. uma nota autorizada só pode ser cancelada **em até 30 minutos**, junto com a venda. Depois disso, nem a nota nem a venda podem ser canceladas.

Falhas da Focus (indisponibilidade, timeout, credencial inválida) **nunca desfazem a venda**: a nota fica pendente, com o motivo, para reenvio. Produto sem NCM também não bloqueia a venda.

O ambiente publicado usa o **modo simulado** (`FOCUS_NFE_MODO=simulado`): o fluxo completo funciona, com chave de acesso de 44 dígitos válida, mas sem valor fiscal, porque a emissão real exige empresa com certificado digital A1, inscrição estadual e CSC. Os modos `homologacao` e `producao` estão prontos e só precisam de `FOCUS_NFE_TOKEN` e `FOCUS_NFE_CNPJ_EMITENTE`.

Detalhes em [docs/integracao/README.md](docs/integracao/README.md).

---

## 8. Documentação

Toda a documentação está na pasta [`docs/`](docs/README.md).

**Fase 2 (implementação):**

- [API REST — endpoints, perfis, JWT e exemplos](docs/api/README.md)
- [Integração externa — Focus NFe (NFC-e)](docs/integracao/README.md)
- [Decisões de arquitetura (ADRs)](docs/decisoes-de-arquitetura.md)
- [Matriz de Rastreabilidade](docs/rastreabilidade/matriz-de-rastreabilidade.md)
- [Segurança — Bandit, pip-audit e OWASP ZAP](docs/seguranca/README.md)
- Swagger da aplicação publicada: https://centralbeer-api.onrender.com/api/docs/

**Fase 1 (planejamento):**

- [Documento de Visão](docs/visao/Documento%20de%20Visao%20-%20CentralBeer.pdf)
- [Planejamento](docs/planejamento/Planejamento%20-%20CentralBeer.pdf)
- [Protótipos e Identidade Visual](docs/prototipos/Prototipos%20e%20Identidade%20-%20CentralBeer.pdf)
- [Contrato Inicial da API](docs/api/Contrato%20Inicial%20API%20-%20CentralBeer.pdf)
- Modelagem (arquitetura, banco de dados, casos de uso e classes): ver o [índice da documentação](docs/README.md#fase-1--planejamento)

Os PDFs da Fase 1 foram mantidos como registro do planejamento. Onde a implementação mudou alguma decisão (autenticação, banco, integração externa, pagamentos, hospedagem), a mudança está registrada nas [alterações na implementação](docs/README.md#alterações-na-implementação-fase-2) e nos [ADRs](docs/decisoes-de-arquitetura.md).

---

## 9. Organização dos diretórios

```text
.
├── apps/
│   ├── core/            # paginação, erros, permissões, health check, comandos
│   ├── usuarios/        # usuário customizado, JWT e gestão de usuários
│   ├── produtos/        # categorias e produtos
│   ├── estoque/         # movimentações de estoque
│   ├── caixa/           # caixa, retiradas/reforços e conferência
│   ├── vendas/          # venda, itens, pagamentos, desconto e cancelamento
│   ├── relatorios/      # relatórios e CSV
│   └── integracoes/     # Focus NFe e NFC-e
├── config/              # settings, urls e wsgi
├── frontend/            # SPA React (Vite)
│   └── src/
│       ├── api/         # cliente axios com renovação de token
│       ├── components/  # layout, rotas protegidas, paginação, estados
│       ├── contexts/    # sessão (AuthContext)
│       ├── hooks/
│       ├── pages/       # uma página por módulo
│       └── utils/       # formatação, cálculos do PDV, downloads
├── docs/                # documentação (Fase 1 e Fase 2)
├── images/              # imagem do README (política de uso de IA)
├── .github/workflows/   # CI
├── Dockerfile
├── entrypoint.sh
├── docker-compose.yml
├── render.yaml          # Blueprint do Render
├── requirements.txt
├── .env.example
└── manage.py
```

Cada app de domínio segue o mesmo padrão: `models.py`, `services.py` (regras de negócio), `selectors.py` (consultas), `serializers.py`, `views.py`, `urls.py`, `filters.py`, `admin.py` e `tests/`.

---

## 10. Participantes

| Nome | Matrícula | Responsabilidade principal |
| --- | --- | --- |
| Bruno dos Santos | 22501077 | Produtos, estoque, integração externa e documentação |
| Carlos Emanuel | 22509279 | Vendas, pagamentos, ponto de venda e interface |
| Gustavo Augusto | 22507421 | Caixa, workflows e publicação |
| Marcelo Eduardo Silva e Santos Lopes | 22605017 | Relatórios, banco de dados e desenvolvimento back-end |

Modelagem, revisão, segurança, testes e apresentação são atividades compartilhadas entre os integrantes.

**Professor responsável:** Felippe Pires Ferreira.

---

## 11. Como executar

### Pré-requisitos

- Python 3.12 (o 3.13 também funciona);
- Node.js 22 (ou 20.19+);
- Git. Docker é opcional.

### Backend

```bash
git clone https://github.com/Bruno-Kowalski/Central-Beer.git
cd Central-Beer
python -m venv .venv
```

Ative o ambiente virtual:

```powershell
.\.venv\Scripts\Activate.ps1        # Windows PowerShell
```

```bash
source .venv/bin/activate           # Linux ou macOS
```

Instale, configure e prepare o banco (SQLite local):

```bash
python -m pip install -r requirements.txt
cp .env.example .env                # Windows: copy .env.example .env
python manage.py migrate
python manage.py seed_demo --senha "Escolha-Uma-Senha" --com-vendas
python manage.py runserver
```

O `seed_demo` cria os usuários `admin.demo` (Administrador) e `atendente.demo` (Atendente) com a senha informada, 6 categorias, 12 produtos e, com `--com-vendas`, um caixa aberto com vendas de exemplo. Ele pode ser executado de novo sem duplicar dados.

- API: http://localhost:8000/api/v1/
- Swagger: http://localhost:8000/api/docs/
- Django Admin: http://localhost:8000/admin/ (somente administradores)

### Frontend

Em outro terminal:

```bash
cd frontend
cp .env.example .env                # Windows: copy .env.example .env
npm install
npm run dev
```

Acesse http://localhost:5173 e entre com `admin.demo` ou `atendente.demo`.

> Use `localhost` e não `127.0.0.1` no navegador: o CORS do backend libera exatamente `http://localhost:5173`.

### Com Docker (backend + PostgreSQL)

Para rodar o backend como em produção, com a mesma imagem do Render e PostgreSQL:

```bash
docker compose up --build           # http://localhost:8000/api/docs/
docker compose down -v              # para e apaga o banco local
```

Se a porta 8000 estiver ocupada: `BACKEND_PORT=18000 docker compose up --build`.

---

## 12. Configuração

As configurações vêm de variáveis de ambiente: arquivo `.env` no desenvolvimento (modelo em [`.env.example`](.env.example)) e painel do Render em produção. **Nenhum segredo é versionado.**

| Variável | Descrição |
| --- | --- |
| `DJANGO_SECRET_KEY` | Chave secreta. Obrigatória com `DJANGO_DEBUG=False` (mínimo de 32 bytes). |
| `DJANGO_DEBUG` | Modo de depuração (`True` só no desenvolvimento). |
| `DJANGO_ALLOWED_HOSTS` | Hosts autorizados. No Render, o host público entra automaticamente. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Origens confiáveis para formulários (Django Admin). |
| `DJANGO_CORS_ALLOWED_ORIGINS` | Origem do frontend (ex.: `http://localhost:5173`). |
| `DATABASE_URL` | Banco: `sqlite:///db.sqlite3` local; connection string do Neon em produção. |
| `JWT_SIGNING_KEY` | Chave de assinatura dos tokens (vazia = usa a `DJANGO_SECRET_KEY`). |
| `JWT_ACCESS_MINUTES` / `JWT_REFRESH_DAYS` | Validade dos tokens (padrão 30 min e 1 dia). |
| `DJANGO_SECURE_SSL_REDIRECT`, `DJANGO_SESSION_COOKIE_SECURE`, `DJANGO_CSRF_COOKIE_SECURE`, `DJANGO_SECURE_HSTS_SECONDS` | Segurança de produção (HTTPS e HSTS). |
| `DJANGO_ADMIN_USERNAME`, `DJANGO_ADMIN_NOME`, `DJANGO_ADMIN_PASSWORD` | Administrador inicial criado no deploy pelo comando `garantir_admin`. |
| `DJANGO_SEED_DEMO` + `DEMO_SENHA` | Dados de demonstração no início do container (opcional). |
| `FOCUS_NFE_MODO` | `simulado` (padrão), `homologacao` ou `producao`. |
| `FOCUS_NFE_TOKEN`, `FOCUS_NFE_CNPJ_EMITENTE` | Credenciais da Focus NFe (só para homologação/produção). |
| `VITE_API_URL` | (frontend) Endereço da API, embutido no build. |

---

## 13. Testes e qualidade

```bash
python manage.py test                                         # 338 testes
python manage.py check --deploy
python manage.py makemigrations --check --dry-run
python manage.py spectacular --validate --fail-on-warn --file schema.yml
cd frontend && npm run lint && npm test && npm run build      # 41 testes de interface
```

A suíte cobre, entre outros cenários:

- **JWT:** login, senha errada, usuário inativo, refresh com rotação, logout com blacklist, rota sem token (401) e atendente em rota de administrador (403);
- **produtos e estoque:** unicidade de códigos, filtros, exclusão bloqueada com histórico, conversão de caixas e saldo nunca negativo;
- **caixa:** não abre dois, retirada sem motivo, retirada maior que o dinheiro em caixa e diferenças de fechamento;
- **vendas:** baixa de estoque, snapshot de preço, soma de pagamentos diferente do total, troco, estoque insuficiente sem gravação parcial, `operacao_uid` repetido sem duplicar a venda, desconto autorizado e cancelamento com estorno;
- **NFC-e:** envio automático, reenvio, consulta de tentativa incerta, falhas da Focus e prazo de cancelamento;
- **concorrência real** (somente PostgreSQL): disputa pela última unidade, *lost update*, `operacao_uid` simultâneo, dois caixas abertos ao mesmo tempo e dois administradores rebaixando um ao outro;
- **schema OpenAPI** gerado sem avisos.

No SQLite, os 5 testes de concorrência são pulados; no CI, a suíte inteira roda em PostgreSQL 18.

### Testes de interface (frontend)

`npm test` roda **41 testes** com **Vitest** e **Testing Library** (jsdom). As telas são testadas como o usuário as usa: os testes localizam campos e botões pelo texto e pelo rótulo, digitam, clicam e usam o teclado. A API é simulada.

- **PDV de ponta a ponta:**
  - leitor de código de barras e busca por nome;
  - venda por caixa e pagamento em dinheiro com troco, feitos só pelo teclado (F2, F6, F7, F10);
  - "Finalizar" bloqueado até quitar;
  - caixa fechado bloqueia a venda;
  - desconto com autorização de administrador;
  - **queda de rede**: tentar de novo reaproveita o mesmo `operacao_uid`, então não há venda duplicada;
  - o corpo enviado **não leva preços nem totais**.
- **Login:** servidor acordando/indisponível, validação, senha errada (o campo é limpo) e retorno à tela de origem.
- **Rotas e menu por perfil:** sem sessão vai para o login, o atendente não abre telas de administrador e o menu esconde Relatórios e Usuários do atendente.
- **Lógica do PDV e formatação:** carrinho, troco, desconto (mesmo arredondamento do servidor) e conversão de valores digitados em centavos.

> No Windows, rode `npm test` pelo PowerShell ou pelo terminal do VS Code. O Git Bash informa a letra do drive em minúscula (`c:/`), e o Vitest acaba carregando os módulos duas vezes.

### Integração contínua

A cada push e pull request, o GitHub Actions ([`ci.yml`](.github/workflows/ci.yml)) executa:

| Job | Verificações |
| --- | --- |
| Backend | Testes em PostgreSQL 18 com `DEBUG=False`, `check --deploy`, migrations em dia e schema OpenAPI |
| Segurança | Bandit (análise estática) e pip-audit (vulnerabilidades em dependências) |
| Docker | Build da imagem de produção |
| Frontend | Lint (oxlint), testes de interface (Vitest) e build |

O Render só publica uma nova versão depois que o CI passa.

### Segurança

- **SAST (Bandit):** sem achados. Quatro falsos positivos (mensagem de erro, exemplos do Swagger e a chave usada só em desenvolvimento) estão marcados com `# nosec` e justificados no código.
- **Dependências (pip-audit):** a auditoria apontou 5 vulnerabilidades no Django REST Framework 3.16.1, entre elas duas que permitiam consumo de memória ilimitado por requisições não autenticadas. A dependência foi atualizada para a 3.18.3 e a nova auditoria não encontrou vulnerabilidades.
- **Configuração de produção:** `check --deploy` sem avisos, HTTPS obrigatório com HSTS, cookies seguros, CORS restrito, CSP no frontend e limite de tentativas no login.
- **DAST (OWASP ZAP):** varredura passiva da produção e varredura ativa da API (todos os endpoints, autenticada) numa cópia local em modo produção, **sem nenhuma falha**. A análise encontrou um bug real, já corrigido: uma condição de corrida ao renomear categorias gerava erro 500 em vez de 409. Também levou à inclusão de cabeçalhos de segurança (CSP na API, CSP do front sem `unsafe-inline`, Permissions-Policy, COOP/CORP/COEP, HSTS em todas as rotas e cookie CSRF `HttpOnly`) e a servir o Swagger UI e o ReDoc pelo próprio backend, sem CDN. Achados, falsos positivos, riscos aceitos e reteste estão em [docs/seguranca](docs/seguranca/README.md).

---

## 14. Publicação (deploy)

A aplicação está publicada no **plano gratuito do Render**, com o banco no **plano gratuito do Neon**:

| Serviço | Onde | Configuração |
| --- | --- | --- |
| Frontend | Render Static Site | `npm ci && npm run build`, rewrite `/*` → `/index.html` e cabeçalhos de segurança |
| Backend | Render Web Service (Docker) | Imagem do `Dockerfile`, Gunicorn com 2 workers, health check em `/health/` |
| Banco | Neon (AWS us-east-1) | PostgreSQL 18, conexão direta com SSL |

Tudo é descrito no [`render.yaml`](render.yaml) (Blueprint). Como o plano gratuito não tem shell nem comando de pré-deploy, o [`entrypoint.sh`](entrypoint.sh) roda a cada início do container, com passos idempotentes:

1. `migrate` (com novas tentativas enquanto o banco acorda);
2. `flushexpiredtokens` (limpa tokens vencidos);
3. `garantir_admin` (cria o administrador inicial só se ele não existir);
4. `seed_demo` (opcional);
5. Gunicorn.

Os segredos (`DJANGO_SECRET_KEY`, `JWT_SIGNING_KEY`, `DATABASE_URL`, senha do administrador) ficam apenas no painel do Render.

---

## 15. Uso de inteligência artificial

A atividade possui orientações específicas sobre o uso de inteligência artificial, representadas também pelo material disponibilizado no template:

![Política de uso de IA — semáforo](images/semaforo.png)

### Declaração de uso

Houve utilização do ChatGPT e do Claude (Anthropic) como ferramentas de apoio durante o projeto.

O uso envolveu principalmente:

- interpretação e discussão do enunciado;
- apoio na organização do repositório;
- discussão de alternativas técnicas;
- apoio na implementação, na revisão de código e na escrita de testes;
- apoio na configuração de infraestrutura, CI e publicação;
- revisão de consistência entre artefatos;
- apoio na organização visual e documental;
- revisão do README e da documentação.

As decisões relacionadas ao domínio do CentralBeer, incluindo estoque, vendas, caixa, pagamentos, regras de negócio e escopo, devem permanecer compreendidas e justificáveis pelos integrantes do grupo.

---

## 16. Contribuição e fluxo de trabalho

### Branches

- `main` — versão publicada e destinada à avaliação;
- `feat/nome` — novas funcionalidades;
- `fix/nome` — correções;
- `docs/nome` — documentação;
- `test/nome` — testes;
- `ci/nome` — automação e infraestrutura.

Toda mudança entra na `main` por pull request, com o CI aprovado, usando *squash merge* (um commit por entrega).

### Padrão de commits

Mensagens curtas, em português, no formato `tipo: descrição`:

```text
feat: adiciona cadastro de produtos
fix: corrige cálculo do troco
docs: atualiza README do CentralBeer
test: adiciona testes de cancelamento
ci: configura testes do Django
```

---

## 17. Histórico de versões

| Versão | Data | Descrição |
| --- | --- | --- |
| `0.0.1` | 03/10/2026 | Fase 1: organização e documentação do CentralBeer |
| `0.1.0` | 29/11/2026 | Backend: base, JWT e Swagger, produtos, estoque, caixa, vendas, relatórios e usuários (PRs #2 a #8) |
| `0.2.0` | 29/11/2026 | Frontend React: login, painel, PDV, caixa e telas de gestão (PRs #9 a #11) |
| `0.3.0` | 30/11/2026 | NFC-e via Focus NFe, tela de notas fiscais, desconto autorizado e atalhos do PDV (PR #12) |
| `1.0.0` | 30/11/2026 | Docker, CI e publicação no Render + Neon (PRs #13 a #15) |

---

## 18. Limitações e próximos passos

### Limitações da versão atual

- um estabelecimento e um caixa aberto por vez;
- NFC-e em modo simulado, sem valor fiscal (a emissão real depende de empresa com certificado A1, inscrição estadual e CSC);
- sem processamento direto de PIX ou cartão: o sistema registra os recebimentos feitos externamente;
- sem múltiplas filiais, vendas fiadas, entregas ou controle de vasilhames retornáveis;
- sem cancelamento parcial de vendas e sem alteração retroativa de caixas fechados;
- o plano gratuito do Render hiberna após cerca de 15 minutos sem uso (primeiro acesso mais lento);
- o refresh token fica no `localStorage` do navegador — ver [ADR-004](docs/decisoes-de-arquitetura.md#adr-004--autenticação-jwt-na-api-e-no-frontend).

### Próximos passos

- homologar a NFC-e com uma empresa real (`FOCUS_NFE_MODO=homologacao`);
- mover o refresh token para um cookie `HttpOnly` quando front e API estiverem no mesmo domínio.

---

## 19. Licença, referências e contato

### Licença

A licença do código desenvolvido pela equipe ainda será definida e adicionada ao repositório.

Materiais de terceiros permanecem sujeitos às suas respectivas licenças e condições de uso.

### Referências

- Ferreira, Felippe Pires. Especificação do trabalho prático de Desenvolvimento Web com Python e Django.
- [Repositório-base do professor](https://github.com/Felippe-Pires/template_projects)
- [Python](https://docs.python.org/3.12/)
- [Django](https://docs.djangoproject.com/en/5.2/)
- [Django REST Framework](https://www.django-rest-framework.org/)
- [Simple JWT](https://django-rest-framework-simplejwt.readthedocs.io/)
- [drf-spectacular](https://drf-spectacular.readthedocs.io/)
- [React](https://react.dev/) e [Vite](https://vite.dev/)
- [Bootstrap](https://getbootstrap.com/docs/5.3/)
- [PostgreSQL](https://www.postgresql.org/docs/)
- [Focus NFe — documentação da API](https://focusnfe.com.br/doc/)
- [Render](https://render.com/docs) e [Neon](https://neon.com/docs)
- [GitHub Actions](https://docs.github.com/en/actions)
- [Bandit](https://bandit.readthedocs.io/) e [pip-audit](https://pypi.org/project/pip-audit/)
- [OWASP ZAP](https://www.zaproxy.org/docs/)

O repositório CentralBeer foi derivado do repositório-base disponibilizado pelo professor para a atividade, preservando a origem do material.

### Repositório

[CentralBeer no GitHub](https://github.com/Bruno-Kowalski/Central-Beer)
