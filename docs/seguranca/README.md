# Segurança — CentralBeer

Este documento reúne as análises de segurança da Fase 2:

- **SAST**, com o Bandit;
- **auditoria de dependências**, com o pip-audit;
- **DAST**, com o OWASP ZAP.

Para cada uma, registra os achados, a gravidade, as correções e o reteste.

## Resumo

| Análise | Ferramenta | Quando | Resultado |
| --- | --- | --- | --- |
| SAST | Bandit | A cada push/PR (CI) | Sem achados. 4 falsos positivos (B105) justificados no código. |
| Dependências | pip-audit | A cada push/PR (CI) | 5 vulnerabilidades no Django REST Framework 3.16.1, corrigidas com a atualização para a 3.18.3. Reauditoria limpa. |
| Configuração | `manage.py check --deploy` | A cada push/PR (CI) | Sem avisos |
| DAST | OWASP ZAP (`zaproxy/zap-stable`) | 30/11/2026 | 0 falhas. 1 bug real (erro 500), corrigido. Cabeçalhos de segurança adicionados. Falsos positivos analisados. |

---

## 1. SAST — Bandit

`bandit -q -r apps config -x "*/tests/*"` roda no job **Segurança** do CI e quebra o build com qualquer achado.

A primeira execução apontou 4 ocorrências de **B105** (*hardcoded password string*, severidade baixa). Todas são falsos positivos e estão marcadas com `# nosec B105`, com a justificativa na linha anterior:

| Arquivo | Trecho | Por que não é senha |
| --- | --- | --- |
| `apps/usuarios/serializers.py` | `"token_invalido": "Refresh token inválido…"` | Mensagem de erro |
| `apps/usuarios/views.py` | `"password": "sua-senha"` | Exemplo do Swagger |
| `apps/usuarios/views_gestao.py` | `"password": "Senha-Forte-2026"` | Exemplo do Swagger |
| `config/settings.py` | `SECRET_KEY = "django-insecure-…"` | Usada só com `DEBUG=True`. Em produção, o servidor não inicia sem `DJANGO_SECRET_KEY`. |

## 2. Dependências — pip-audit

`pip-audit -r requirements.txt` roda no CI.

A primeira auditoria encontrou **5 vulnerabilidades no `djangorestframework` 3.16.1**:

| Identificador | Corrigida em | Impacto |
| --- | --- | --- |
| PYSEC-2026-3827 | 3.17.2 | `request.data` contornava o `DATA_UPLOAD_MAX_MEMORY_SIZE` (corpo JSON/form sem limite de memória) |
| PYSEC-2026-3828 | 3.17.2 | O `AdminRenderer` podia expor dados protegidos ao renderizar um erro 400 |
| CVE-2026-114136 | 3.18.2 | Um atacante **não autenticado** forçava alocação de memória arbitrária pelo parâmetro `charset` |
| CVE-2026-114137 | 3.18.2 | A exclusão pelo `TokenProxy` não revogava o token |
| CVE-2026-114138 | 3.18.2 | A negociação de conteúdo com `Accept` malicioso tinha custo quadrático (DoS) |

Duas delas permitiam esgotar a memória de uma instância de 512 MB com requisições anônimas. A dependência foi atualizada para a **3.18.3**. O simplejwt e o drf-spectacular continuaram compatíveis, a suíte passou e a **reauditoria não encontrou vulnerabilidades**.

---

## 3. DAST — OWASP ZAP

### Metodologia

| Varredura | Alvo | Tipo | Por quê |
| --- | --- | --- | --- |
| Baseline (`zap-baseline.py`) | **Produção**: front (`centralbeer.onrender.com`) e API (`centralbeer-api.onrender.com/api/docs/`) | Passiva: spider e análise das respostas, pouco tráfego | Avalia a configuração real publicada: HTTPS, cabeçalhos e cookies |
| API scan (`zap-api-scan.py`) | **Cópia local em modo produção** (mesma imagem Docker, PostgreSQL 18, `DEBUG=False`), guiada pelo schema OpenAPI e autenticada com o JWT de um administrador descartável | **Ativa**: injeção de SQL, comandos e templates, XSS, path traversal etc. em todos os endpoints | A varredura ativa dispara milhares de requisições de ataque. Contra o Render gratuito, ela pararia no limite de requisições (429) e poderia derrubar o serviço. |

Na cópia local, só para a varredura ativa, o limite de requisições foi aumentado (senão o ZAP receberia apenas 429) e o redirecionamento HTTPS foi desligado (não há TLS local). Todo o resto, inclusive o código e a imagem, é igual à produção.

### Resultado da primeira execução

| Varredura | FAIL | WARN | PASS |
| --- | --- | --- | --- |
| Baseline — front (produção) | 0 | 9 | 59 |
| Baseline — API (produção) | 0 | 10 | 58 |
| API scan ativo (local) | 0 | 4 | 118 |

### Achados e tratamento

| # | Achado (risco ZAP) | Onde | Análise | Tratamento |
| --- | --- | --- | --- | --- |
| 1 | **SQL Injection** (Alto) + **Erro 500** (Baixo) | `PUT`/`PATCH /categorias/{id}/` | **Bug real, mas não é injeção.** O ZAP envia requisições em paralelo: duas renomeações para o mesmo nome passavam juntas pela validação de nome único, e a segunda esbarrava na restrição do banco (`uq_categoria_nome_ci`), gerando `IntegrityError` → **500**. A variação entre `AND 1=1` e `AND 1=2` vinha só da colisão de nomes. O ORM usa parâmetros, então não há SQL montado com texto do usuário. | **Corrigido:** a gravação da categoria converte o `IntegrityError` em **409 `categoria_duplicada`**, como já era feito para produtos. Testes novos simulam a corrida. |
| 2 | SQL Injection (Alto) | `POST /vendas/autorizar-desconto/` (`autorizador_username`) | **Falso positivo.** Com um administrador logado, o endpoint ignora o autorizador informado (o próprio admin autoriza), e a resposta muda a cada segundo porque a autorização assinada carrega um carimbo de tempo. Reproduzido como atendente: `admin.demo`, `… AND 1=1 --`, `… AND 1=2 --` e `' OR '1'='1` devolvem o mesmo 403. | Nenhum |
| 3 | Content Security Policy ausente (Médio) | API: todas as respostas | O Django 5.2 não envia CSP. | **Corrigido:** novo `CabecalhosSegurancaMiddleware`. JSON, CSV e páginas de erro recebem `default-src 'none'; frame-ancestors 'none'`. Swagger, ReDoc e Admin recebem uma política própria, com `script-src 'self'`. |
| 4 | Sub Resource Integrity ausente (Médio) e Cross-Domain JS (Baixo) | `/api/docs/` | O Swagger UI e o ReDoc vinham da CDN como **`@latest`**, ou seja, qualquer versão futura seria executada. | **Corrigido:** primeiro as versões foram fixadas e a CSP passou a liberar só esses caminhos. Depois, os arquivos do Swagger UI e do ReDoc passaram a ser **servidos pelo próprio backend** (`drf-spectacular-sidecar`, versão fixa no `requirements.txt`, entregues pelo WhiteNoise). Nenhum script de terceiros vem de CDN, e a CSP das páginas é `script-src 'self'`. |
| 5 | CSP `style-src 'unsafe-inline'` (Médio) | Front (produção) | Desnecessário: o build do Vite não gera estilos inline, e o React aplica a prop `style` pelo DOM. | **Corrigido:** removido do `render.yaml`. O `connect-src` também ficou restrito à API (antes era `https://*.onrender.com`). |
| 6 | Permissions-Policy ausente (Baixo) | Front e API | — | **Corrigido:** câmera, microfone, geolocalização, pagamento, USB e sensores desabilitados. |
| 7 | COOP / CORP / COEP ausentes (Baixo) | Front e API | Na API, a view padrão do Swagger no drf-spectacular **força** `Cross-Origin-Opener-Policy: unsafe-none`. | **Corrigido:** COOP, CORP e COEP (`require-corp`) no front. Na API, CORP `same-origin` e troca para a `SpectacularSwaggerSplitView`, que mantém o COOP `same-origin` do Django e entrega o script de inicialização como arquivo, sem script inline. |
| 8 | Cookie sem `HttpOnly` (Baixo) | `csrftoken` (Swagger/Admin) | A API usa JWT; nenhum JavaScript precisa ler esse cookie. | **Corrigido:** `CSRF_COOKIE_HTTPONLY = True` |
| 9 | HSTS ausente (Baixo) | Front: `/robots.txt` | O Render já envia HSTS nas páginas, mas não em todas as respostas. | **Corrigido:** HSTS declarado no `render.yaml` para todas as rotas |
| 10 | Unexpected Content-Type (Baixo) | Rotas fora de `/api/v1/` | O scanner de API esperava JSON e recebeu a página HTML 404 padrão do Django em caminhos inexistentes. | Aceito: comportamento esperado |
| 11 | Informativos | — | "Comentário suspeito" (a palavra `admin` no JS minificado), aplicação SPA e diretivas de cache do Render | Nenhum (falsos positivos ou informativos) |

**Achado extra durante o reteste:** o ReDoc `@latest` (3.2.0) não funciona com o template do drf-spectacular, porque usa `import.meta` e exige `<script type="module">`. A página `/api/redoc/` ficava em branco. A fixação na 2.5.4 corrigiu o problema. Hoje o ReDoc vem do `drf-spectacular-sidecar`, cujo bundle funciona com o template.

### Reteste (após as correções)

| Varredura | FAIL | WARN | PASS | Observação |
| --- | --- | --- | --- | --- |
| API scan ativo (local) | 0 | 2 | 119 | **Nenhum erro 500.** Restaram: "SQL Injection" no `POST /categorias/`, falso positivo (o texto do ataque é gravado literalmente como nome; ao repetir `AND 1=1`, a resposta é "nome duplicado", e com `AND 1=2` é 201), e o Content-Type do achado 10. |
| Baseline — páginas da API (local) | 0 | 6 | 62 | CSP, Permissions-Policy, CORP, COOP e o cookie resolvidos. `style-src 'unsafe-inline'` e COEP aparecem só em `/api/docs/` (riscos aceitos). |
| Baseline — front (**produção**, após o deploy) | 0 | 6 | 62 | Antes: 9 avisos. CSP sem `unsafe-inline`, Permissions-Policy e COOP/CORP/COEP resolvidos. O HSTS ainda faltava só no `/robots.txt`, que o Render respondia com um 404 próprio, sem os cabeçalhos configurados. Corrigido com um `robots.txt` real (que também pede para buscadores não indexarem o sistema). Os demais avisos são informativos de cache e de SPA. |
| Baseline — API (**produção**, após o deploy) | 0 | 7 | 61 | Antes: 10 avisos. CSP, Permissions-Policy, CORP, COOP e cookie resolvidos. Restam só os riscos aceitos das páginas de documentação e informativos de cache. (Depois, a causa dos avisos de SRI e de JavaScript de outro domínio foi removida: o Swagger passou a ser servido pelo backend, sem CDN. A mudança foi conferida no navegador e em testes automatizados, sem uma nova varredura do ZAP.) |

Em produção, o front e o ReDoc foram conferidos no navegador depois do deploy: sem violações de CSP ou COEP no console, e o ReDoc voltou a renderizar.

Os cabeçalhos e o comportamento corrigidos têm testes automatizados em `apps/core/tests/test_cabecalhos_seguranca.py` e `apps/produtos/tests/test_produtos.py`, que rodam no CI.

### Riscos aceitos

| Risco | Justificativa e mitigação |
| --- | --- |
| `style-src 'unsafe-inline'` em `/api/docs/`, `/api/redoc/` e `/admin/` | Os templates de terceiros (Swagger, ReDoc e Django Admin) têm blocos `<style>`, e o ReDoc injeta estilos em tempo de execução. Scripts continuam sem `'unsafe-inline'`. |
| Sem COEP nas páginas de documentação da API | Exigiria cabeçalho CORP das fontes externas do ReDoc (Google Fonts). O isolamento entre origens já é garantido pelo COOP `same-origin`. |
| Refresh token no `localStorage` | Ver [ADR-004](../decisoes-de-arquitetura.md#adr-004--autenticação-jwt-na-api-e-no-frontend). A CSP estrita do front (`script-src 'self'`, sem estilos inline) é a principal mitigação contra XSS. |

### Observação (fora do escopo de segurança)

Os administradores criados pelo sistema (tela de Usuários, `seed_demo` e `garantir_admin`) entram no **Django Admin**, mas não têm permissões de modelo, porque não são superusuários do Django. Por isso o Admin aparece vazio para eles. A aplicação não depende do Django Admin: toda a gestão é feita pela interface e pela API.

### Como reproduzir

```bash
# Passiva, contra a produção
docker run --rm -v "$PWD:/zap/wrk" zaproxy/zap-stable \
  zap-baseline.py -t https://centralbeer.onrender.com -r front.html -I

# Ativa, contra uma cópia local (nunca contra a produção)
docker run --rm --network <rede-do-alvo> -v "$PWD:/zap/wrk" zaproxy/zap-stable \
  zap-api-scan.py -t http://<alvo>:8000/api/schema/ -f openapi -r api.html -I \
  -z "-config replacer.full_list(0).matchtype=REQ_HEADER \
      -config replacer.full_list(0).matchstr=Authorization \
      -config replacer.full_list(0).replacement='Bearer <access-de-um-admin-de-teste>' \
      -config replacer.full_list(0).enabled=true"
```
