# ADR-004 — Autenticação JWT na API e no frontend

- **Situação:** aceita
- **Data:** 29/11/2026
- **Em relação à Fase 1:** substitui a autenticação por sessão + CSRF na interface web e por `Authorization: Token` na API (Documento de Arquitetura e Contrato Inicial da API)

## Contexto

A Fase 1 previa duas formas de autenticação: sessão do Django, protegida por CSRF, na interface web, e token simples do DRF para consumidores externos da API.

Na Fase 2, o professor passou a exigir **autenticação JWT** na API. Como a interface virou uma SPA que consome a mesma API ([ADR-001](ADR-001-monolito-modular-com-spa.md)), uma única forma de autenticação passou a atender os dois casos.

## Decisão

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

### Armazenamento no frontend

- O **token de acesso fica só em memória**, numa variável do módulo do cliente HTTP. Ele some ao recarregar a página.
- O **refresh token fica no `localStorage`** (`centralbeer.refresh`), para manter a sessão ao recarregar a página ou abrir outra aba.
- O cliente axios renova o access ao receber 401, com **uma única renovação compartilhada** por várias requisições simultâneas. Ele também trata o caso de outra aba ter rotacionado o token. O logout é sincronizado entre abas.

## Consequências e trade-off do `localStorage`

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

## Alternativas consideradas

- **Sessão do Django + CSRF:** não atende à exigência de JWT para a API.
- **Token simples do DRF (`TokenAuthentication`):** não expira sozinho e também não atende à exigência.
- **Refresh em cookie `HttpOnly`:** mais seguro contra XSS, mas inviável com front e API em sites diferentes (ver acima).
