"""Concorrência real na gestão de usuários (somente PostgreSQL)."""

import unittest

from django.db import connection
from django.test import TransactionTestCase

from apps.usuarios import services
from apps.usuarios.models import Usuario
from apps.vendas.tests.test_concorrencia import executar_em_paralelo


@unittest.skipUnless(connection.vendor == "postgresql", "requer PostgreSQL (bloqueio de linha real)")
class ConcorrenciaUsuariosTests(TransactionTestCase):
    def test_dois_admins_rebaixando_um_ao_outro_ao_mesmo_tempo(self):
        ana = Usuario.objects.create_user("ana", "Ana", "Senha-Forte-123", perfil=Usuario.Perfil.ADMINISTRADOR)
        caio = Usuario.objects.create_user("caio", "Caio", "Senha-Forte-123", perfil=Usuario.Perfil.ADMINISTRADOR)

        resultados = executar_em_paralelo([
            lambda: services.atualizar_usuario(caio, executor=ana, perfil=Usuario.Perfil.ATENDENTE),
            lambda: services.atualizar_usuario(ana, executor=caio, perfil=Usuario.Perfil.ATENDENTE),
        ])

        erros = [erro for _, erro in resultados if erro is not None]
        self.assertEqual(len(erros), 1, resultados)  # um passa, o outro é barrado (sem deadlock)
        self.assertEqual(getattr(erros[0], "codigo", None), "ultimo_administrador", erros)
        self.assertEqual(Usuario.objects.filter(perfil=Usuario.Perfil.ADMINISTRADOR, ativo=True).count(), 1)
