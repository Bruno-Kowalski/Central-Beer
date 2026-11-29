from unittest import mock

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import DatabaseError
from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework import exceptions
from rest_framework.request import Request
from rest_framework.test import APIRequestFactory, force_authenticate
from rest_framework.views import APIView

from apps.core.exceptions import ConflitoError, RegraNegocioError, tratador_excecoes
from apps.core.pagination import PaginacaoPadrao
from apps.core.permissions import (
    EhAdministrador,
    EhAtendenteOuAdministrador,
    SomenteLeituraOuAdministrador,
)
from apps.usuarios.models import Usuario


class HealthCheckTests(TestCase):
    def test_banco_ok_retorna_200(self):
        resposta = self.client.get("/health/")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.json(), {"status": "ok", "banco": "ok"})

    def test_banco_indisponivel_retorna_503(self):
        with mock.patch("apps.core.views.connection.cursor", side_effect=DatabaseError("fora")):
            with self.assertLogs("apps.core.views", level="ERROR"):
                resposta = self.client.get("/health/")
        self.assertEqual(resposta.status_code, 503)
        self.assertEqual(resposta.json()["status"], "erro")

    def test_health_e_publico_e_so_get(self):
        self.assertEqual(self.client.post("/health/").status_code, 405)

    @override_settings(SECURE_SSL_REDIRECT=True)
    def test_health_nao_redireciona_para_https(self):
        self.assertEqual(self.client.get("/health/").status_code, 200)


class ConfiguracaoTests(SimpleTestCase):
    def test_idioma_e_fuso(self):
        from django.conf import settings

        self.assertEqual(settings.LANGUAGE_CODE, "pt-br")
        self.assertEqual(settings.TIME_ZONE, "America/Sao_Paulo")
        self.assertTrue(settings.USE_TZ)


class TratadorExcecoesTests(SimpleTestCase):
    def test_regra_negocio_retorna_400_padronizado(self):
        resposta = tratador_excecoes(
            RegraNegocioError("Estoque insuficiente.", codigo="estoque_insuficiente"), {}
        )
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(
            resposta.data,
            {"detail": "Estoque insuficiente.", "codigo": "estoque_insuficiente", "erros": {}},
        )

    def test_conflito_retorna_409(self):
        resposta = tratador_excecoes(ConflitoError("Já existe um caixa aberto."), {})
        self.assertEqual(resposta.status_code, 409)
        self.assertEqual(resposta.data["codigo"], "conflito")

    def test_validacao_drf_traz_erros_por_campo(self):
        resposta = tratador_excecoes(
            exceptions.ValidationError({"nome": ["Este campo é obrigatório."]}), {}
        )
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(resposta.data["codigo"], "dados_invalidos")
        self.assertIn("nome", resposta.data["erros"])

    def test_validacao_django_vira_400(self):
        resposta = tratador_excecoes(DjangoValidationError({"motivo": "Obrigatório."}), {})
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("motivo", resposta.data["erros"])

    def test_nao_autenticado_retorna_401_padronizado(self):
        request = Request(APIRequestFactory().get("/"))
        context = {"request": request, "view": APIView()}
        exc = exceptions.NotAuthenticated()
        exc.auth_header = "Bearer"
        resposta = tratador_excecoes(exc, context)
        self.assertEqual(resposta.status_code, 401)
        self.assertEqual(resposta.data["codigo"], "not_authenticated")
        self.assertIn("detail", resposta.data)

    def test_excecao_desconhecida_nao_e_tratada(self):
        self.assertIsNone(tratador_excecoes(ValueError("x"), {}))


class PaginacaoTests(SimpleTestCase):
    def test_formato_do_contrato(self):
        request = Request(APIRequestFactory().get("/itens/", {"page": 2, "page_size": 5}))
        paginador = PaginacaoPadrao()
        pagina = paginador.paginate_queryset(list(range(12)), request)
        resposta = paginador.get_paginated_response(pagina)
        self.assertEqual(
            list(resposta.data.keys()),
            ["count", "page", "page_size", "next", "previous", "results"],
        )
        self.assertEqual(resposta.data["count"], 12)
        self.assertEqual(resposta.data["page"], 2)
        self.assertEqual(resposta.data["page_size"], 5)
        self.assertEqual(resposta.data["results"], [5, 6, 7, 8, 9])

    def test_page_size_padrao_e_limite(self):
        paginador = PaginacaoPadrao()
        self.assertEqual(paginador.page_size, 20)
        request = Request(APIRequestFactory().get("/", {"page_size": 1000}))
        self.assertEqual(paginador.get_page_size(request), 100)


class PermissoesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = Usuario.objects.create_user(
            "admin", "Admin", "senha-forte-123", perfil=Usuario.Perfil.ADMINISTRADOR
        )
        cls.atendente = Usuario.objects.create_user("atend", "Atendente", "senha-forte-123")
        cls.inativo = Usuario.objects.create_user(
            "inativo", "Inativo", "senha-forte-123",
            perfil=Usuario.Perfil.ADMINISTRADOR, ativo=False,
        )

    def _checar(self, permissao, usuario, metodo="get"):
        django_request = getattr(APIRequestFactory(), metodo)("/")
        if usuario is not None:
            force_authenticate(django_request, user=usuario)
        request = APIView().initialize_request(django_request)
        return permissao().has_permission(request, None)

    def test_eh_administrador(self):
        self.assertTrue(self._checar(EhAdministrador, self.admin))
        self.assertFalse(self._checar(EhAdministrador, self.atendente))
        self.assertFalse(self._checar(EhAdministrador, self.inativo))
        self.assertFalse(self._checar(EhAdministrador, None))

    def test_eh_atendente_ou_administrador(self):
        self.assertTrue(self._checar(EhAtendenteOuAdministrador, self.admin))
        self.assertTrue(self._checar(EhAtendenteOuAdministrador, self.atendente))
        self.assertFalse(self._checar(EhAtendenteOuAdministrador, None))

    def test_somente_leitura_ou_administrador(self):
        self.assertTrue(self._checar(SomenteLeituraOuAdministrador, self.atendente, "get"))
        self.assertFalse(self._checar(SomenteLeituraOuAdministrador, self.atendente, "post"))
        self.assertTrue(self._checar(SomenteLeituraOuAdministrador, self.admin, "post"))
        self.assertFalse(self._checar(SomenteLeituraOuAdministrador, None, "get"))
