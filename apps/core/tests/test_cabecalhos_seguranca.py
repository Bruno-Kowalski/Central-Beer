"""Cabeçalhos de segurança apontados pela análise com o OWASP ZAP."""

import re

from django.conf import settings
from django.test import TestCase, override_settings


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

    def test_swagger_sem_script_inline_e_com_versao_fixa(self):
        resposta = self.client.get("/api/docs/")
        self.assertEqual(resposta.status_code, 200)
        html = resposta.content.decode()
        self.assertNotIn("@latest", html)
        self.assertIn(f"swagger-ui-dist@{settings.SWAGGER_UI_VERSAO}/swagger-ui-bundle.js", html)
        scripts = re.findall(r"<script[^>]*>", html)
        self.assertTrue(scripts)
        self.assertTrue(all("src=" in tag for tag in scripts), scripts)  # nenhum script inline

        csp = resposta["Content-Security-Policy"]
        script_src = next(d for d in csp.split("; ") if d.startswith("script-src"))
        self.assertNotIn("unsafe-inline", script_src)
        self.assertIn(f"{settings.CDN_SWAGGER_UI}/", script_src)
        # A view "split" não força o "unsafe-none" da view padrão do drf-spectacular.
        self.assertEqual(resposta["Cross-Origin-Opener-Policy"], "same-origin")

    def test_script_de_inicializacao_do_swagger_e_servido_a_parte(self):
        resposta = self.client.get("/api/docs/", {"script": ""})
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("javascript", resposta["Content-Type"])
        self.assertIn("SwaggerUIBundle", resposta.content.decode())

    def test_redoc_com_versao_fixa(self):
        html = self.client.get("/api/redoc/").content.decode()
        self.assertNotIn("@latest", html)
        self.assertIn(f"redoc@{settings.REDOC_VERSAO}/bundles/redoc.standalone.js", html)

    # Com DEBUG=False (CI) o storage é o manifest do WhiteNoise, que exige collectstatic:
    # aqui basta o storage simples para renderizar a página de login do Admin.
    @override_settings(STORAGES={
        **settings.STORAGES,
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    })
    def test_cookie_csrf_nao_e_acessivel_por_javascript(self):
        resposta = self.client.get("/admin/login/")
        self.assertTrue(resposta.cookies["csrftoken"]["httponly"])
