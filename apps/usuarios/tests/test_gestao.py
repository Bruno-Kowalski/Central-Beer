from django.core.cache import cache
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from apps.usuarios.models import Usuario

URL = "/api/v1/usuarios/"
SENHA = "Senha-Forte-123"


class GestaoUsuariosTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = Usuario.objects.create_user("admin", "Ana Admin", SENHA, perfil=Usuario.Perfil.ADMINISTRADOR)
        cls.atendente = Usuario.objects.create_user("atendente", "Beto Atendente", SENHA)

    def setUp(self):
        cache.clear()
        self.autenticar(self.admin)

    def autenticar(self, usuario):
        token = RefreshToken.for_user(usuario).access_token
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def criar(self, **dados):
        corpo = {"username": "maria.silva", "nome": "Maria Silva", "password": "Outra-Senha-456", **dados}
        return self.client.post(URL, corpo, format="json")

    def login(self, username, senha):
        return self.client.post("/api/v1/auth/login/", {"username": username, "password": senha}, format="json")

    # --- consulta --------------------------------------------------------------

    def test_lista_e_filtros(self):
        resposta = self.client.get(URL)
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data["count"], 2)
        self.assertEqual(self.client.get(URL, {"perfil": "ATENDENTE"}).data["count"], 1)
        self.assertEqual(self.client.get(URL, {"busca": "beto"}).data["results"][0]["username"], "atendente")

    def test_nunca_expoe_senha(self):
        corpo = self.client.get(f"{URL}{self.atendente.id}/").content.decode()
        self.assertNotIn("password", corpo)
        self.assertNotIn("pbkdf2", corpo)
        self.assertIn("ultimo_acesso", corpo)

    def test_atendente_nao_acessa(self):
        self.autenticar(self.atendente)
        self.assertEqual(self.client.get(URL).status_code, 403)
        self.assertEqual(self.criar().status_code, 403)
        self.assertEqual(self.client.patch(f"{URL}{self.admin.id}/", {"ativo": False}, format="json").status_code, 403)

    def test_sem_exclusao_nem_put(self):
        self.assertEqual(self.client.delete(f"{URL}{self.atendente.id}/").status_code, 405)
        self.assertEqual(self.client.put(f"{URL}{self.atendente.id}/", {}, format="json").status_code, 405)

    # --- criação ---------------------------------------------------------------

    def test_cria_usuario_que_consegue_logar(self):
        resposta = self.criar(perfil="ATENDENTE")
        self.assertEqual(resposta.status_code, 201, resposta.data)
        self.assertEqual(resposta.data["perfil"], "ATENDENTE")
        self.assertTrue(resposta.data["ativo"])
        self.assertNotIn("password", resposta.data)
        self.assertEqual(self.login("maria.silva", "Outra-Senha-456").status_code, 200)

    def test_username_unico_sem_diferenciar_maiusculas(self):
        resposta = self.criar(username="ATENDENTE")
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(resposta.data["codigo"], "username_duplicado")

    def test_senha_fraca(self):
        for senha in ("123", "12345678", "password", "maria.silva"):
            with self.subTest(senha=senha):
                resposta = self.criar(password=senha)
                self.assertEqual(resposta.status_code, 400)
                self.assertIn("password", resposta.data["erros"])
        self.assertFalse(Usuario.objects.filter(username="maria.silva").exists())

    def test_campos_invalidos(self):
        resposta = self.client.post(URL, {"username": "nome com espaço", "perfil": "GERENTE"}, format="json")
        self.assertEqual(resposta.status_code, 400)
        for campo in ("username", "nome", "perfil", "password"):
            self.assertIn(campo, resposta.data["erros"])

    # --- alteração -------------------------------------------------------------

    def test_altera_nome_e_perfil(self):
        resposta = self.client.patch(f"{URL}{self.atendente.id}/", {"nome": "Beto Promovido", "perfil": "ADMINISTRADOR"},
                                     format="json")
        self.assertEqual(resposta.status_code, 200, resposta.data)
        self.assertEqual(resposta.data["perfil"], "ADMINISTRADOR")
        self.atendente.refresh_from_db()
        self.assertTrue(self.atendente.is_staff)

    def test_username_nao_e_alteravel(self):
        self.client.patch(f"{URL}{self.atendente.id}/", {"username": "outro"}, format="json")
        self.atendente.refresh_from_db()
        self.assertEqual(self.atendente.username, "atendente")

    def test_inativar_bloqueia_login_e_revoga_sessao(self):
        refresh = self.login("atendente", SENHA).data["refresh"]
        resposta = self.client.patch(f"{URL}{self.atendente.id}/", {"ativo": False}, format="json")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(self.login("atendente", SENHA).status_code, 401)
        self.assertEqual(self.client.post("/api/v1/auth/refresh/", {"refresh": refresh}, format="json").status_code, 401)

    def test_trocar_senha_revoga_sessoes(self):
        refresh = self.login("atendente", SENHA).data["refresh"]
        resposta = self.client.patch(f"{URL}{self.atendente.id}/", {"password": "Nova-Senha-789"}, format="json")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(self.login("atendente", SENHA).status_code, 401)
        self.assertEqual(self.login("atendente", "Nova-Senha-789").status_code, 200)
        self.assertEqual(self.client.post("/api/v1/auth/refresh/", {"refresh": refresh}, format="json").status_code, 401)

    def test_nova_senha_fraca(self):
        resposta = self.client.patch(f"{URL}{self.atendente.id}/", {"password": "123"}, format="json")
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(self.login("atendente", SENHA).status_code, 200)

    def test_admin_nao_inativa_a_si_mesmo_nem_se_rebaixa(self):
        for dados in ({"ativo": False}, {"perfil": "ATENDENTE"}):
            with self.subTest(dados=dados):
                resposta = self.client.patch(f"{URL}{self.admin.id}/", dados, format="json")
                self.assertEqual(resposta.status_code, 400)
                self.assertEqual(resposta.data["codigo"], "alteracao_propria_bloqueada")
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.ativo)

    def test_com_dois_admins_um_pode_rebaixar_o_outro(self):
        outro_admin = Usuario.objects.create_user("admin2", "Caio Admin", SENHA, perfil=Usuario.Perfil.ADMINISTRADOR)
        resposta = self.client.patch(f"{URL}{outro_admin.id}/", {"perfil": "ATENDENTE"}, format="json")
        self.assertEqual(resposta.status_code, 200)

    def test_ultimo_administrador_nao_pode_ser_removido(self):
        # Pela API isso já é barrado pela regra de alteração própria; o service garante
        # a regra mesmo quando quem executa não é o próprio admin (ex.: corrida, script).
        from apps.core.exceptions import ConflitoError
        from apps.usuarios import services

        for dados in ({"ativo": False}, {"perfil": Usuario.Perfil.ATENDENTE}):
            with self.subTest(dados=dados), self.assertRaises(ConflitoError) as ctx:
                services.atualizar_usuario(self.admin, executor=self.atendente, **dados)
            self.assertEqual(ctx.exception.codigo, "ultimo_administrador")
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.ativo)
        self.assertEqual(self.admin.perfil, Usuario.Perfil.ADMINISTRADOR)

    def test_reativar_usuario(self):
        Usuario.objects.filter(pk=self.atendente.pk).update(ativo=False)
        resposta = self.client.patch(f"{URL}{self.atendente.id}/", {"ativo": True}, format="json")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(self.login("atendente", SENHA).status_code, 200)
