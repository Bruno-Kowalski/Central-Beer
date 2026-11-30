from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView, TokenVerifyView

from apps.core.serializers import respostas_erro

from .serializers import (
    LoginRespostaSerializer,
    LoginSerializer,
    LogoutSerializer,
    UsuarioResumoSerializer,
)

TAG_AUTH = ["Autenticação"]


@extend_schema(
    tags=TAG_AUTH,
    summary="Login",
    description=(
        "Autentica com usuário e senha e devolve o par de tokens JWT e os dados do usuário. "
        "Use o `access` no header `Authorization: Bearer <access>`. Limite: 10 tentativas por minuto."
    ),
    responses={200: LoginRespostaSerializer, **respostas_erro(400, 401, 429)},
    examples=[
        OpenApiExample(
            "Credenciais",
            # Falso positivo do bandit: exemplo do Swagger.
            value={"username": "admin", "password": "sua-senha"},  # nosec B105
            request_only=True,
        ),
    ],
)
class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer
    throttle_classes = [ScopedRateThrottle, AnonRateThrottle]
    throttle_scope = "login"


@extend_schema(
    tags=TAG_AUTH,
    summary="Renovar tokens",
    description=(
        "Troca um refresh token válido por um novo par de tokens. "
        "O refresh antigo é revogado (rotação com blacklist)."
    ),
    responses={200: TokenRefreshSerializer, **respostas_erro(400, 401)},
)
class RefreshView(TokenRefreshView):
    pass


@extend_schema(
    tags=TAG_AUTH,
    summary="Verificar token",
    description="Valida um token (access ou refresh). Responde 200 se válido e 401 se não.",
    responses={200: None, **respostas_erro(400, 401)},
)
class VerifyView(TokenVerifyView):
    pass


class LogoutView(APIView):
    # Público: basta possuir o refresh token. Sem autenticação para que um
    # access expirado no header não impeça o logout.
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = LogoutSerializer

    @extend_schema(
        tags=TAG_AUTH,
        summary="Logout",
        description="Revoga o refresh token informado (blacklist). O access expira sozinho.",
        request=LogoutSerializer,
        responses={205: None, **respostas_erro(400)},
    )
    def post(self, request):
        serializer = LogoutSerializer(data=request.data, context={})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(status=status.HTTP_205_RESET_CONTENT)


class MeView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = UsuarioResumoSerializer

    @extend_schema(
        tags=TAG_AUTH,
        summary="Usuário logado",
        description="Dados do usuário dono do token de acesso.",
        responses={200: UsuarioResumoSerializer, **respostas_erro(401)},
    )
    def get(self, request):
        return Response(UsuarioResumoSerializer(request.user).data)
