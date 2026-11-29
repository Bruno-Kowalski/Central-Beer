from rest_framework.permissions import SAFE_METHODS, BasePermission

PERFIL_ADMINISTRADOR = "ADMINISTRADOR"
PERFIL_ATENDENTE = "ATENDENTE"


def _ativo(user):
    return bool(user and user.is_authenticated and getattr(user, "ativo", False))


def eh_administrador(user):
    return _ativo(user) and user.perfil == PERFIL_ADMINISTRADOR


class EhAdministrador(BasePermission):
    """Somente usuários com perfil ADMINISTRADOR."""

    message = "Ação permitida apenas para administradores."

    def has_permission(self, request, view):
        return eh_administrador(request.user)


class EhAtendenteOuAdministrador(BasePermission):
    """Usuários operacionais: ATENDENTE ou ADMINISTRADOR."""

    message = "Ação permitida apenas para atendentes ou administradores."

    def has_permission(self, request, view):
        return _ativo(request.user) and request.user.perfil in {
            PERFIL_ATENDENTE,
            PERFIL_ADMINISTRADOR,
        }


class SomenteLeituraOuAdministrador(BasePermission):
    """Leitura para qualquer usuário autenticado; escrita só para ADMINISTRADOR."""

    message = "Alterações permitidas apenas para administradores."

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return _ativo(request.user)
        return eh_administrador(request.user)
