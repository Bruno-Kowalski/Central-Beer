"""Cabeçalhos de segurança que o Django 5.2 não envia sozinho.

Adicionados após a análise com o OWASP ZAP (Content-Security-Policy,
Permissions-Policy e Cross-Origin-Resource-Policy). A API responde JSON e CSV,
que nunca são renderizados como página: eles recebem a política mais restrita.
As únicas páginas HTML (Swagger UI, ReDoc e Django Admin) recebem uma CSP que
libera somente as versões fixadas do Swagger UI e do ReDoc na CDN.
"""

from django.conf import settings

# Únicas páginas HTML de verdade; todo o resto (inclusive as páginas de erro) fica com a CSP restrita.
PREFIXOS_PAGINAS = ("/api/docs/", "/api/redoc/", "/admin/")


class CabecalhosSegurancaMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        resposta = self.get_response(request)
        pagina = request.path.startswith(PREFIXOS_PAGINAS) and resposta.get("Content-Type", "").startswith("text/html")
        resposta.headers.setdefault(
            "Content-Security-Policy", settings.CSP_PAGINAS if pagina else settings.CSP_API
        )
        resposta.headers.setdefault("Permissions-Policy", settings.PERMISSIONS_POLICY)
        # Requisições CORS (o front) não são afetadas; bloqueia só a inclusão "no-cors" por outros sites.
        resposta.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
        return resposta
