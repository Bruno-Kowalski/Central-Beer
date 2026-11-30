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
        # Falso positivo do bandit: mensagem de erro, não é senha.
        "token_invalido": "Refresh token inválido, expirado ou já revogado.",  # nosec B105
    }

    def validate_refresh(self, valor):
        try:
            self.context["token"] = RefreshToken(valor)
        except TokenError:
            self.fail("token_invalido")
        return valor

    def save(self, **kwargs):
        self.context["token"].blacklist()


# --- Gestão de usuários (somente administradores) --------------------------


class UsuarioSerializer(serializers.ModelSerializer):
    """Conta de acesso. A senha nunca é devolvida."""

    ultimo_acesso = serializers.DateTimeField(source="last_login", read_only=True, allow_null=True)

    class Meta:
        model = Usuario
        fields = ["id", "username", "nome", "perfil", "ativo", "criado_em", "ultimo_acesso"]
        read_only_fields = fields


class UsuarioCriacaoSerializer(serializers.Serializer):
    username = serializers.RegexField(
        r"^[\w.@+-]+$",
        max_length=150,
        help_text="Nome de acesso: letras, números e . @ + - _",
        error_messages={"invalid": "Use apenas letras, números e os caracteres . @ + - _"},
    )
    nome = serializers.CharField(max_length=150)
    perfil = serializers.ChoiceField(choices=Usuario.Perfil.choices, default=Usuario.Perfil.ATENDENTE)
    ativo = serializers.BooleanField(default=True)
    password = serializers.CharField(
        write_only=True, trim_whitespace=False, style={"input_type": "password"},
        help_text="Senha inicial (mínimo de 8 caracteres, não pode ser comum nem só números).",
    )


class UsuarioAlteracaoSerializer(serializers.Serializer):
    """Alteração parcial: envie só o que mudar. O username não é alterável."""

    nome = serializers.CharField(max_length=150, required=False)
    perfil = serializers.ChoiceField(choices=Usuario.Perfil.choices, required=False)
    ativo = serializers.BooleanField(required=False)
    password = serializers.CharField(
        write_only=True, required=False, trim_whitespace=False, style={"input_type": "password"},
        help_text="Nova senha. Ao trocar, as sessões abertas do usuário são encerradas.",
    )
