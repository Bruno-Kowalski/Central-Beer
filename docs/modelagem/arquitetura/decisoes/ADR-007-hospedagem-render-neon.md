# ADR-007 — Hospedagem no Render e no Neon com Docker

- **Situação:** aceita
- **Data:** 30/11/2026
- **Em relação à Fase 1:** substitui a publicação no PythonAnywhere com promoção manual

## Contexto

O projeto precisa ficar publicado na Internet **sem custo**. A Fase 1 previa o PythonAnywhere. Na Fase 2, a entrega foi definida para o **plano gratuito do Render** (aplicação) e do **Neon** (PostgreSQL).

O plano gratuito impõe limitações que afetam o código:

- não há comando de pré-deploy nem shell;
- não há disco persistente;
- a memória é de cerca de 512 MB;
- o serviço hiberna após cerca de 15 minutos sem acesso.

## Decisão

| Componente | Serviço | Como |
| --- | --- | --- |
| Backend | Render Web Service, `runtime: docker`, `plan: free`, região `virginia` | Imagem do `Dockerfile` (python:3.12-slim, usuário sem root, `collectstatic` no build) e Gunicorn com 2 workers |
| Frontend | Render Static Site | `npm ci && npm run build`, rewrite `/*` → `/index.html` e cabeçalhos de segurança (CSP, `X-Frame-Options`, `nosniff`) |
| Banco | Neon gratuito, AWS us-east-1 | PostgreSQL 18 via `DATABASE_URL` ([ADR-002](ADR-002-banco-de-dados.md)) |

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

## Consequências

- O mesmo `Dockerfile` serve para produção, para o `docker-compose.yml` local e para o CI, o que reduz diferenças entre ambientes.
- O primeiro acesso depois da hibernação leva até cerca de 1 minuto.
- O `entrypoint.sh` precisa ter finais de linha LF (fixado no `.gitattributes`), porque o repositório é editado no Windows.

## Alternativas consideradas

- **PythonAnywhere:** sem Docker no plano gratuito e com publicação manual.
- **Banco do Render:** o plano gratuito expira; o Neon gratuito não expira.
