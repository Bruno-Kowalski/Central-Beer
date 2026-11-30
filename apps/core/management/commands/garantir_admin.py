"""Garante que exista um administrador inicial (usado no deploy, sem shell no servidor).

Lê DJANGO_ADMIN_USERNAME, DJANGO_ADMIN_NOME e DJANGO_ADMIN_PASSWORD e só cria a
conta se ela ainda não existir. Nunca altera a senha de quem já existe e nunca
imprime a senha. Roda a cada início do container (entrypoint.sh), então precisa
ser idempotente e rápido.

    python manage.py garantir_admin
"""

import os

from django.core.management.base import BaseCommand, CommandError

from apps.core.exceptions import ConflitoError, RegraNegocioError
from apps.usuarios.models import Usuario
from apps.usuarios.services import criar_usuario


class Command(BaseCommand):
    help = "Cria o administrador inicial a partir de DJANGO_ADMIN_* se ele ainda não existir."

    def handle(self, *args, **opcoes):
        username = os.getenv("DJANGO_ADMIN_USERNAME", "").strip()
        nome = os.getenv("DJANGO_ADMIN_NOME", "").strip() or username
        senha = os.getenv("DJANGO_ADMIN_PASSWORD", "")

        if not username:
            self.stdout.write("garantir_admin: DJANGO_ADMIN_USERNAME não definida; nada a fazer.")
            return

        existente = Usuario.objects.filter(username__iexact=username).first()
        if existente is not None:
            self._informar_existente(existente)
            return

        if not senha:
            raise CommandError(
                f"garantir_admin: o usuário '{username}' não existe e DJANGO_ADMIN_PASSWORD não foi definida."
            )

        try:
            criar_usuario(username=username, nome=nome, password=senha, perfil=Usuario.Perfil.ADMINISTRADOR)
        except ConflitoError:  # outra instância criou no mesmo instante
            self.stdout.write(f"garantir_admin: administrador '{username}' já existe.")
            return
        except RegraNegocioError as erro:
            problemas = "; ".join(m for mensagens in erro.erros.values() for m in mensagens) or erro.mensagem
            raise CommandError(f"garantir_admin: não foi possível criar '{username}': {problemas}") from None

        self.stdout.write(self.style.SUCCESS(f"garantir_admin: administrador '{username}' criado."))

    def _informar_existente(self, usuario):
        if usuario.perfil == Usuario.Perfil.ADMINISTRADOR and usuario.ativo:
            self.stdout.write(f"garantir_admin: administrador '{usuario.username}' já existe.")
            return
        # Não promove nem reativa sozinho: isso é decisão de um administrador, pela tela de Usuários.
        self.stdout.write(
            self.style.WARNING(
                f"garantir_admin: '{usuario.username}' já existe, mas não é um administrador ativo. Nada foi alterado."
            )
        )
