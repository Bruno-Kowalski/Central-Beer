from rest_framework import serializers


class ErroSerializer(serializers.Serializer):
    """Formato padrão de erro da API (usado na documentação OpenAPI)."""

    detail = serializers.CharField(help_text="Mensagem legível para o usuário.")
    codigo = serializers.CharField(help_text="Código estável do erro, ex.: 'estoque_insuficiente'.")
    erros = serializers.DictField(
        child=serializers.ListField(child=serializers.CharField()),
        help_text="Erros por campo (somente em erros de validação).",
    )


RESPOSTAS_ERRO = {
    400: ErroSerializer,
    401: ErroSerializer,
    403: ErroSerializer,
    404: ErroSerializer,
    409: ErroSerializer,
    429: ErroSerializer,
    502: ErroSerializer,
}


def respostas_erro(*codigos):
    """Subconjunto de RESPOSTAS_ERRO para @extend_schema(responses=...)."""
    return {codigo: RESPOSTAS_ERRO[codigo] for codigo in codigos}
