from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.response import Response

from apps.core.permissions import EhAdministrador
from apps.core.serializers import respostas_erro

from . import services
from .filters import UsuarioFilter
from .models import Usuario
from .serializers import UsuarioAlteracaoSerializer, UsuarioCriacaoSerializer, UsuarioSerializer


@extend_schema_view(
    list=extend_schema(
        summary="Listar usuários",
        description="Somente administradores. Filtros por perfil, situação e busca por nome/nome de acesso.",
        responses={200: UsuarioSerializer(many=True), **respostas_erro(401, 403)},
    ),
    retrieve=extend_schema(
        summary="Detalhar usuário", description="Somente administradores.",
        responses={200: UsuarioSerializer, **respostas_erro(401, 403, 404)},
    ),
)
@extend_schema(tags=["Usuários"])
class UsuarioViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Gestão de contas (UC11). Não há exclusão: usuários com histórico são inativados."""

    permission_classes = [EhAdministrador]
    serializer_class = UsuarioSerializer
    filterset_class = UsuarioFilter
    ordering_fields = ["nome", "username", "criado_em"]
    ordering = ["nome"]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        return Usuario.objects.all()

    @extend_schema(
        summary="Cadastrar usuário",
        description="Somente administradores. A senha passa pelas regras de segurança do Django.",
        request=UsuarioCriacaoSerializer,
        responses={201: UsuarioSerializer, **respostas_erro(400, 401, 403, 409)},
        examples=[OpenApiExample("Atendente", request_only=True, value={
            # Falso positivo do bandit: exemplo do Swagger.
            "username": "maria.silva", "nome": "Maria Silva", "perfil": "ATENDENTE", "password": "Senha-Forte-2026"})],  # nosec B105
    )
    def create(self, request):
        entrada = UsuarioCriacaoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        usuario = services.criar_usuario(**entrada.validated_data)
        return Response(UsuarioSerializer(usuario).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        summary="Alterar usuário",
        description=(
            "Somente administradores. Altera nome, perfil, situação e/ou senha. Use `{\"ativo\": false}` para "
            "inativar. Inativar ou trocar a senha encerra as sessões do usuário. Não é possível inativar a si "
            "mesmo, retirar o próprio perfil de administrador nem deixar a loja sem administrador ativo (409)."
        ),
        request=UsuarioAlteracaoSerializer,
        responses={200: UsuarioSerializer, **respostas_erro(400, 401, 403, 404, 409)},
    )
    def partial_update(self, request, pk=None):
        usuario = self.get_object()
        entrada = UsuarioAlteracaoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        usuario = services.atualizar_usuario(usuario, executor=request.user, **entrada.validated_data)
        return Response(UsuarioSerializer(usuario).data)
