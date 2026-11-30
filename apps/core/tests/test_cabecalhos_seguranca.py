"""Cabeçalhos de segurança apontados pela análise com o OWASP ZAP."""

import re

from django.conf import settings
from django.test import TestCase, override_settings

# Com DEBUG=False (CI), o storage é o manifest do WhiteNoise, que exige collectstatic.
# Para renderizar Swagger, ReDoc e Admin nos testes, basta o storage simples.
ESTATICOS_SIMPLES = override_settings(STORAGES={
    **settings.STORAGES,
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})


def scripts_e_folhas(html):
    """Endereços de todos os <script src> e <link href> da página."""
    return re.findall(r'<(?:script|link)[^>]+(?:src|href)="([^"]+)"', html)


class CabecalhosSegurancaTests(TestCase):
    def test_resposta_json_recebe_csp_mais_restrita(self):
        resposta = self.client.get("/health/")
        self.assertEqual(resposta["Content-Security-Policy"], settings.CSP_API)
        self.assertIn("default-src 'none'", resposta["Content-Security-Policy"])
        self.assertIn("camera=()", resposta["Permissions-Policy"])
        self.assertEqual(resposta["Cross-Origin-Resource-Policy"], "same-origin")

    def test_pagina_de_erro_html_tambem_recebe_csp_restrita(self):
        resposta = self.client.get("/rota-que-nao-existe/")
        self.assertEqual(resposta.status_code, 404)
        self.assertEqual(resposta["Content-Security-Policy"], settings.CSP_API)

    @ESTATICOS_SIMPLES
    def test_swagger_servido_pelo_backend_sem_script_inline(self):
        resposta = self.client.get("/api/docs/")
        self.assertEqual(resposta.status_code, 200)
        html = resposta.content.decode()
        self.assertNotIn("cdn.jsdelivr.net", html)
        self.assertIn("/static/drf_spectacular_sidecar/swagger-ui-dist/swagger-ui-bundle.js", html)
        self.assertTrue(all(url.startswith("/") for url in scripts_e_folhas(html)))
        scripts = re.findall(r"<script[^>]*>", html)
        self.assertTrue(scripts)
        self.assertTrue(all("src=" in tag for tag in scripts), scripts)  # nenhum script inline

        csp = resposta["Content-Security-Policy"]
        self.assertIn("script-src 'self';", csp + ";")  # só scripts da própria origem
        # A view "split" não força o "unsafe-none" da view padrão do drf-spectacular.
        self.assertEqual(resposta["Cross-Origin-Opener-Policy"], "same-origin")

    @ESTATICOS_SIMPLES
    def test_script_de_inicializacao_do_swagger_e_servido_a_parte(self):
        resposta = self.client.get("/api/docs/", {"script": ""})
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("javascript", resposta["Content-Type"])
        self.assertIn("SwaggerUIBundle", resposta.content.decode())

    @ESTATICOS_SIMPLES
    def test_redoc_servido_pelo_backend(self):
        html = self.client.get("/api/redoc/").content.decode()
        self.assertNotIn("cdn.jsdelivr.net", html)
        self.assertIn("/static/drf_spectacular_sidecar/redoc/bundles/redoc.standalone.js", html)

    @ESTATICOS_SIMPLES
    def test_cookie_csrf_nao_e_acessivel_por_javascript(self):
        resposta = self.client.get("/admin/login/")
        self.assertTrue(resposta.cookies["csrftoken"]["httponly"])
