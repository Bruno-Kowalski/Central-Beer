"""Regras de negócio da gestão de usuários (UC11).

Usuários nunca são excluídos (preservam o histórico de vendas, caixas e
movimentações): são inativados. A loja nunca pode ficar sem um administrador
ativo.
"""

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from apps.core.exceptions import ConflitoError, RegraNegocioError

from .models import Usuario

CAMPOS_EDITAVEIS = {"nome", "perfil", "ativo", "password"}


def _validar_senha(senha, usuario):
    try:
        validate_password(senha, user=usuario)
    except DjangoValidationError as exc:
        raise RegraNegocioError(
            "A senha não atende aos requisitos de segurança.",
            codigo="senha_fraca",
            erros={"password": list(exc.messages)},
        ) from None


def _validar_username_unico(username, ignorar_id=None):
    existentes = Usuario.objects.filter(username__iexact=username)
    if ignorar_id is not None:
        existentes = existentes.exclude(pk=ignorar_id)
    if existentes.exists():
        raise RegraNegocioError(
            "Já existe um usuário com este nome de acesso.",
            codigo="username_duplicado",
            erros={"username": ["Já existe um usuário com este nome de acesso."]},
        )


def revogar_sessoes(usuario):
    """Revoga todos os refresh tokens emitidos para o usuário (força novo login)."""
    pendentes = OutstandingToken.objects.filter(user=usuario).exclude(blacklistedtoken__isnull=False)
    BlacklistedToken.objects.bulk_create(
        [BlacklistedToken(token=token) for token in pendentes], ignore_conflicts=True
    )


def _administradores_ativos(excluir_id=None):
    admins = Usuario.objects.filter(perfil=Usuario.Perfil.ADMINISTRADOR, ativo=True)
    if excluir_id is not None:
        admins = admins.exclude(pk=excluir_id)
    return admins


@transaction.atomic
def criar_usuario(*, username, nome, password, perfil=Usuario.Perfil.ATENDENTE, ativo=True):
    """Cria uma conta de acesso com senha validada pelas regras do Django."""
    username = username.strip()
    nome = nome.strip()
    _validar_username_unico(username)
    usuario = Usuario(username=username, nome=nome, perfil=perfil, ativo=ativo)
    _validar_senha(password, usuario)
    usuario.set_password(password)
    try:
        with transaction.atomic():
            usuario.save()
    except IntegrityError as exc:  # corrida entre duas criações com o mesmo username
        raise ConflitoError("Já existe um usuário com este nome de acesso.", codigo="username_duplicado") from exc
    return usuario


@transaction.atomic
def atualizar_usuario(usuario, *, executor, **dados):
    """Atualiza nome, perfil, situação e/ou senha.

    - O administrador não pode inativar a si mesmo nem retirar o próprio perfil
      de administrador (evita perder o acesso no meio da sessão).
    - A loja não pode ficar sem administrador ativo.
    - Inativar ou trocar a senha revoga as sessões abertas do usuário.
    """
    desconhecidos = set(dados) - CAMPOS_EDITAVEIS
    if desconhecidos:
        raise ValueError(f"Campos não editáveis: {sorted(desconhecidos)}")

    if "perfil" in dados or "ativo" in dados:
        # Bloqueia todos os admins ativos, sempre na mesma ordem, ANTES do usuário alvo:
        # duas alterações simultâneas (um admin rebaixando o outro) ficam em fila e a
        # segunda enxerga o resultado da primeira, sem deadlock.
        list(_administradores_ativos().select_for_update().order_by("pk"))
    usuario = Usuario.objects.select_for_update().get(pk=usuario.pk)
    perfil = dados.get("perfil", usuario.perfil)
    ativo = dados.get("ativo", usuario.ativo)
    deixa_de_ser_admin_ativo = usuario.perfil == Usuario.Perfil.ADMINISTRADOR and usuario.ativo and (
        perfil != Usuario.Perfil.ADMINISTRADOR or not ativo
    )

    if usuario.pk == executor.pk and deixa_de_ser_admin_ativo:
        raise RegraNegocioError(
            "Você não pode inativar a própria conta nem remover o próprio perfil de administrador.",
            codigo="alteracao_propria_bloqueada",
        )
    if deixa_de_ser_admin_ativo:
        if not _administradores_ativos(excluir_id=usuario.pk).exists():
            raise ConflitoError(
                "A loja precisa de pelo menos um administrador ativo.", codigo="ultimo_administrador"
            )

    if "nome" in dados:
        usuario.nome = dados["nome"].strip()
    usuario.perfil = perfil
    usuario.ativo = ativo
    senha_trocada = "password" in dados
    if senha_trocada:
        _validar_senha(dados["password"], usuario)
        usuario.set_password(dados["password"])
    usuario.save()

    if senha_trocada or not usuario.ativo:
        revogar_sessoes(usuario)
    return usuario
