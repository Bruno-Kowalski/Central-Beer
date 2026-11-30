from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from apps.usuarios.models import Usuario

SENHA = "Senha-Forte-Do-Deploy-2026"


def rodar(**env):
    saida = StringIO()
    variaveis = {"DJANGO_ADMIN_USERNAME": "", "DJANGO_ADMIN_NOME": "", "DJANGO_ADMIN_PASSWORD": "", **env}
    with mock.patch.dict("os.environ", variaveis):
        call_command("garantir_admin", stdout=saida)
    return saida.getvalue()


class GarantirAdminTests(TestCase):
    def test_sem_username_nao_faz_nada(self):
        saida = rodar()
        self.assertIn("nada a fazer", saida)
        self.assertFalse(Usuario.objects.exists())

    def test_cria_administrador_ativo(self):
        saida = rodar(DJANGO_ADMIN_USERNAME="dono", DJANGO_ADMIN_NOME="Dono da Loja", DJANGO_ADMIN_PASSWORD=SENHA)
        usuario = Usuario.objects.get(username="dono")
        self.assertEqual(usuario.perfil, Usuario.Perfil.ADMINISTRADOR)
        self.assertTrue(usuario.ativo)
        self.assertEqual(usuario.nome, "Dono da Loja")
        self.assertTrue(usuario.check_password(SENHA))
        self.assertIn("criado", saida)
        self.assertNotIn(SENHA, saida)

    def test_nome_vazio_usa_o_username(self):
        rodar(DJANGO_ADMIN_USERNAME="dono", DJANGO_ADMIN_PASSWORD=SENHA)
        self.assertEqual(Usuario.objects.get(username="dono").nome, "dono")

    def test_idempotente_e_nao_troca_a_senha(self):
        rodar(DJANGO_ADMIN_USERNAME="dono", DJANGO_ADMIN_PASSWORD=SENHA)
        saida = rodar(DJANGO_ADMIN_USERNAME="DONO", DJANGO_ADMIN_PASSWORD="Outra-Senha-Qualquer-99")
        self.assertIn("já existe", saida)
        self.assertEqual(Usuario.objects.count(), 1)
        self.assertTrue(Usuario.objects.get().check_password(SENHA))

    def test_existente_sem_perfil_admin_nao_e_promovido(self):
        Usuario.objects.create_user("caixa", "Caixa", SENHA)
        saida = rodar(DJANGO_ADMIN_USERNAME="caixa", DJANGO_ADMIN_PASSWORD=SENHA)
        self.assertIn("não é um administrador ativo", saida)
        self.assertEqual(Usuario.objects.get().perfil, Usuario.Perfil.ATENDENTE)

    def test_sem_senha_falha(self):
        with self.assertRaisesMessage(CommandError, "DJANGO_ADMIN_PASSWORD"):
            rodar(DJANGO_ADMIN_USERNAME="dono")
        self.assertFalse(Usuario.objects.exists())

    def test_senha_fraca_falha_sem_exibir_a_senha(self):
        with self.assertRaises(CommandError) as contexto:
            rodar(DJANGO_ADMIN_USERNAME="dono", DJANGO_ADMIN_PASSWORD="123")
        self.assertNotIn("'123'", str(contexto.exception))
        self.assertFalse(Usuario.objects.exists())
