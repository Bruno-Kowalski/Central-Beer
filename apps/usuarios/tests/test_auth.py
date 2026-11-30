from datetime import timedelta
from io import StringIO
from unittest import mock

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import path
from rest_framework.response import Response
from rest_framework.test import APITestCase
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from apps.core.permissions import EhAdministrador
from apps.core.tests.test_cabecalhos_seguranca import ESTATICOS_SIMPLES
from apps.usuarios.models import Usuario

SENHA = "Senha-Forte-123"


class _SomenteAdminView(APIView):
    permission_classes = [EhAdministrador]

    def get(self, request):
        return Response({"ok": True})


# URLconf de teste: as rotas reais + uma rota restrita a administradores
# (as rotas de Admin do domínio chegam nas próximas etapas).
from config.urls import urlpatterns as _urls_reais  # noqa: E402

urlpatterns = _urls_reais + [path("api/v1/teste/somente-admin/", _SomenteAdminView.as_view())]


@override_settings(ROOT_URLCONF="apps.usuarios.tests.test_auth")
class AuthJWTTests(APITestCase):
    LOGIN = "/api/v1/auth/login/"
    REFRESH = "/api/v1/auth/refresh/"
    LOGOUT = "/api/v1/auth/logout/"
    VERIFY = "/api/v1/auth/verify/"
    ME = "/api/v1/auth/me/"

    @classmethod
    def setUpTestData(cls):
        cls.admin = Usuario.objects.create_user(
            "admin", "Ana Administradora", SENHA, perfil=Usuario.Perfil.ADMINISTRADOR
        )
        cls.atendente = Usuario.objects.create_user("atendente", "Beto Atendente", SENHA)
        cls.inativo = Usuario.objects.create_user("inativo", "Caio Inativo", SENHA, ativo=False)

    def setUp(self):
        cache.clear()  # zera contadores de throttling entre os testes

    def _login(self, username="atendente", password=SENHA):
        return self.client.post(self.LOGIN, {"username": username, "password": password}, format="json")

    def _autenticar(self, usuario):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(usuario).access_token}")

    # --- login -------------------------------------------------------------

    def test_login_ok_devolve_tokens_e_usuario(self):
        resposta = self._login()
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(set(resposta.data), {"access", "refresh", "usuario"})
        self.assertEqual(
            resposta.data["usuario"],
            {"id": self.atendente.id, "username": "atendente", "nome": "Beto Atendente", "perfil": "ATENDENTE"},
        )

    def test_login_inclui_claims_nome_e_perfil(self):
        access = AccessToken(self._login(username="admin").data["access"])
        self.assertEqual(access["nome"], "Ana Administradora")
        self.assertEqual(access["perfil"], "ADMINISTRADOR")
        self.assertEqual(access["user_id"], str(self.admin.id))

    def test_login_atualiza_last_login(self):
        self._login()
        self.atendente.refresh_from_db()
        self.assertIsNotNone(self.atendente.last_login)

    def test_login_nao_expoe_senha(self):
        corpo = self._login().content.decode()
        self.assertNotIn(SENHA, corpo)
        self.assertNotIn("pbkdf2", corpo)
        self.assertNotIn("password", corpo)

    def test_senha_errada_retorna_401_padronizado(self):
        resposta = self._login(password="errada")
        self.assertEqual(resposta.status_code, 401)
        self.assertEqual(resposta.data["codigo"], "no_active_account")
        self.assertEqual(resposta.data["detail"], "Usuário ou senha inválidos, ou usuário inativo.")

    def test_usuario_inexistente_retorna_401(self):
        self.assertEqual(self._login(username="ninguem").status_code, 401)

    def test_usuario_inativo_nao_loga(self):
        self.assertEqual(self._login(username="inativo").status_code, 401)

    def test_login_sem_campos_retorna_400(self):
        resposta = self.client.post(self.LOGIN, {}, format="json")
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(resposta.data["codigo"], "dados_invalidos")
        self.assertIn("username", resposta.data["erros"])
        self.assertIn("password", resposta.data["erros"])

    def test_login_tem_limite_de_tentativas(self):
        taxas = {"user": "1000/hour", "anon": "1000/hour", "login": "3/minute"}
        with mock.patch.object(SimpleRateThrottle, "THROTTLE_RATES", taxas):
            for _ in range(3):
                self._login(password="errada")
            resposta = self._login()
        self.assertEqual(resposta.status_code, 429)
        self.assertEqual(resposta.data["codigo"], "throttled")
        self.assertIn("Retry-After", resposta)

    def test_taxa_de_login_configurada(self):
        self.assertEqual(SimpleRateThrottle.THROTTLE_RATES["login"], "10/minute")

    # --- refresh / verify --------------------------------------------------

    def test_refresh_devolve_novo_par_e_revoga_o_antigo(self):
        refresh = self._login().data["refresh"]
        resposta = self.client.post(self.REFRESH, {"refresh": refresh}, format="json")
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("access", resposta.data)
        self.assertIn("refresh", resposta.data)
        self.assertNotEqual(resposta.data["refresh"], refresh)

        reuso = self.client.post(self.REFRESH, {"refresh": refresh}, format="json")
        self.assertEqual(reuso.status_code, 401)
        self.assertEqual(reuso.data["codigo"], "token_not_valid")

    def test_refresh_invalido_retorna_401(self):
        resposta = self.client.post(self.REFRESH, {"refresh": "lixo"}, format="json")
        self.assertEqual(resposta.status_code, 401)

    def test_refresh_de_usuario_desativado_falha(self):
        refresh = self._login().data["refresh"]
        Usuario.objects.filter(pk=self.atendente.pk).update(ativo=False)
        resposta = self.client.post(self.REFRESH, {"refresh": refresh}, format="json")
        self.assertEqual(resposta.status_code, 401)

    def test_verify(self):
        access = self._login().data["access"]
        self.assertEqual(self.client.post(self.VERIFY, {"token": access}, format="json").status_code, 200)
        self.assertEqual(self.client.post(self.VERIFY, {"token": "lixo"}, format="json").status_code, 401)

    # --- logout ------------------------------------------------------------

    def test_logout_coloca_refresh_na_blacklist(self):
        refresh = self._login().data["refresh"]
        resposta = self.client.post(self.LOGOUT, {"refresh": refresh}, format="json")
        self.assertEqual(resposta.status_code, 205)

        depois = self.client.post(self.REFRESH, {"refresh": refresh}, format="json")
        self.assertEqual(depois.status_code, 401)

    def test_logout_duas_vezes_retorna_400(self):
        refresh = self._login().data["refresh"]
        self.client.post(self.LOGOUT, {"refresh": refresh}, format="json")
        resposta = self.client.post(self.LOGOUT, {"refresh": refresh}, format="json")
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("refresh", resposta.data["erros"])

    def test_logout_funciona_com_access_expirado_no_header(self):
        refresh = self._login().data["refresh"]
        expirado = AccessToken.for_user(self.atendente)
        expirado.set_exp(lifetime=-timedelta(minutes=1))
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {expirado}")
        resposta = self.client.post(self.LOGOUT, {"refresh": refresh}, format="json")
        self.assertEqual(resposta.status_code, 205)

    # --- rotas protegidas --------------------------------------------------

    def test_me_devolve_usuario_logado(self):
        self._autenticar(self.admin)
        resposta = self.client.get(self.ME)
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data["username"], "admin")
        self.assertEqual(resposta.data["perfil"], "ADMINISTRADOR")

    def test_rota_protegida_sem_token_retorna_401(self):
        resposta = self.client.get(self.ME)
        self.assertEqual(resposta.status_code, 401)
        self.assertEqual(resposta.data["codigo"], "not_authenticated")
        self.assertEqual(resposta["WWW-Authenticate"], 'Bearer realm="api"')

    def test_token_invalido_retorna_401(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer lixo")
        resposta = self.client.get(self.ME)
        self.assertEqual(resposta.status_code, 401)
        self.assertEqual(resposta.data["codigo"], "token_not_valid")

    def test_access_de_usuario_desativado_retorna_401(self):
        self._autenticar(self.atendente)
        Usuario.objects.filter(pk=self.atendente.pk).update(ativo=False)
        self.assertEqual(self.client.get(self.ME).status_code, 401)

    def test_atendente_em_rota_de_admin_retorna_403(self):
        self._autenticar(self.atendente)
        resposta = self.client.get("/api/v1/teste/somente-admin/")
        self.assertEqual(resposta.status_code, 403)
        self.assertEqual(resposta.data["codigo"], "permission_denied")
        self.assertEqual(resposta.data["detail"], "Ação permitida apenas para administradores.")

    def test_admin_em_rota_de_admin_retorna_200(self):
        self._autenticar(self.admin)
        self.assertEqual(self.client.get("/api/v1/teste/somente-admin/").status_code, 200)


class DocumentacaoOpenAPITests(TestCase):
    def test_schema_gera_sem_erros_nem_avisos(self):
        saida = StringIO()
        call_command("spectacular", "--validate", "--fail-on-warn", stdout=saida, stderr=StringIO())
        schema = saida.getvalue()
        self.assertIn("/api/v1/auth/login/", schema)
        self.assertIn("jwtAuth", schema)

    @ESTATICOS_SIMPLES
    def test_rotas_de_documentacao_sao_publicas(self):
        for url in ("/api/schema/", "/api/docs/", "/api/redoc/"):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
