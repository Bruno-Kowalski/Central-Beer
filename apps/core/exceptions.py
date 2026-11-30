"""Exceções de regra de negócio e tratador padronizado de erros da API.

Formato de erro: {"detail": "mensagem", "codigo": "codigo_do_erro", "erros": {...}}
"""

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import ProtectedError, RestrictedError
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler


class RegraNegocioError(Exception):
    """Violação de regra de negócio levantada pelos services (HTTP 400)."""

    status_code = status.HTTP_400_BAD_REQUEST
    codigo_padrao = "regra_negocio"

    def __init__(self, mensagem, codigo=None, erros=None):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.codigo = codigo or self.codigo_padrao
        self.erros = erros or {}


class ConflitoError(RegraNegocioError):
    """Conflito com o estado atual (HTTP 409), ex.: caixa já aberto, produto com histórico."""

    status_code = status.HTTP_409_CONFLICT
    codigo_padrao = "conflito"


class AutorizacaoNegadaError(RegraNegocioError):
    """Operação que exige autorização de outro perfil não foi autorizada (HTTP 403)."""

    status_code = status.HTTP_403_FORBIDDEN
    codigo_padrao = "autorizacao_negada"


class ServicoExternoError(RegraNegocioError):
    """Serviço externo (ex.: Focus NFe) indisponível ou mal configurado (HTTP 502).
    A mensagem vai para o usuário: nunca inclua token, URL com credencial ou corpo bruto."""

    status_code = status.HTTP_502_BAD_GATEWAY
    codigo_padrao = "servico_externo_indisponivel"


MENSAGENS_PADRAO = {
    "not_authenticated": "Autenticação necessária.",
    "authentication_failed": "Credenciais inválidas.",
    "permission_denied": "Você não tem permissão para executar esta ação.",
    "not_found": "Recurso não encontrado.",
    "method_not_allowed": "Método não permitido.",
    "throttled": "Muitas requisições. Tente novamente em instantes.",
}


def _corpo(detail, codigo, erros=None):
    return {"detail": detail, "codigo": codigo, "erros": erros or {}}


def tratador_excecoes(exc, context):
    if isinstance(exc, RegraNegocioError):
        return Response(_corpo(exc.mensagem, exc.codigo, exc.erros), status=exc.status_code)

    if isinstance(exc, (ProtectedError, RestrictedError)):
        return Response(
            _corpo(
                "Registro possui histórico vinculado e não pode ser excluído. Inative-o.",
                "registro_protegido",
            ),
            status=status.HTTP_409_CONFLICT,
        )

    if isinstance(exc, DjangoValidationError):
        erros = exc.message_dict if hasattr(exc, "error_dict") else {"non_field_errors": exc.messages}
        exc = exceptions.ValidationError(erros)
    elif isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, DjangoPermissionDenied):
        exc = exceptions.PermissionDenied()

    response = exception_handler(exc, context)
    if response is None:
        return None

    if isinstance(exc, exceptions.ValidationError):
        erros = response.data if isinstance(response.data, dict) else {"non_field_errors": response.data}
        response.data = _corpo("Dados inválidos.", "dados_invalidos", erros)
        return response

    codigo = _codigo(exc)
    if isinstance(exc, exceptions.Throttled):
        detail = MENSAGENS_PADRAO["throttled"]
    else:
        detail = response.data.get("detail") if isinstance(response.data, dict) else None
        detail = str(detail) if detail else MENSAGENS_PADRAO.get(codigo, "Erro na requisição.")
    response.data = _corpo(detail, codigo)
    return response


def _codigo(exc):
    """Código específico da exceção (ex.: 'token_not_valid', 'no_active_account') ou o padrão."""
    codes = exc.get_codes() if hasattr(exc, "get_codes") else None
    if isinstance(codes, str):
        return codes
    if isinstance(codes, dict) and isinstance(codes.get("code"), str):
        return codes["code"]  # InvalidToken do simplejwt: {"detail", "code", "messages"}
    return getattr(exc, "default_code", "erro")
