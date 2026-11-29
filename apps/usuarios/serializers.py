from rest_framework import serializers
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Usuario


class UsuarioResumoSerializer(serializers.ModelSerializer):
    """Dados públicos do usuário. Nunca expõe senha, hash ou tokens."""

    class Meta:
        model = Usuario
        fields = ["id", "username", "nome", "perfil"]
        read_only_fields = fields


class UsuarioNomeSerializer(serializers.ModelSerializer):
    """Identificação mínima do usuário em registros de histórico (id e nome)."""

    class Meta:
        model = Usuario
        fields = ["id", "nome"]
        read_only_fields = fields


class LoginSerializer(TokenObtainPairSerializer):
    """Login JWT: devolve access, refresh e os dados do usuário.

    Usuário inativo (ativo=False) não autentica: o ModelBackend recusa
    porque Usuario.is_active reflete o campo `ativo`.
    """

    default_error_messages = {
        "no_active_account": "Usuário ou senha inválidos, ou usuário inativo.",
    }

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["nome"] = user.nome
        token["perfil"] = user.perfil
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data["usuario"] = UsuarioResumoSerializer(self.user).data
        return data


class LoginRespostaSerializer(serializers.Serializer):
    """Somente documentação: corpo de resposta do login."""

    access = serializers.CharField()
    refresh = serializers.CharField()
    usuario = UsuarioResumoSerializer()


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(help_text="Refresh token a ser revogado.")

    default_error_messages = {
        "token_invalido": "Refresh token inválido, expirado ou já revogado.",
    }

    def validate_refresh(self, valor):
        try:
            self.context["token"] = RefreshToken(valor)
        except TokenError:
            self.fail("token_invalido")
        return valor

    def save(self, **kwargs):
        self.context["token"].blacklist()
