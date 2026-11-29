from rest_framework import serializers

from apps.core.choices import ModoQuantidade
from apps.produtos.models import Produto
from apps.usuarios.models import Usuario

from .models import MovimentacaoEstoque

Tipo = MovimentacaoEstoque.Tipo

TIPOS_AJUSTE_CHOICES = [
    (Tipo.AJUSTE_POSITIVO.value, Tipo.AJUSTE_POSITIVO.label),
    (Tipo.AJUSTE_NEGATIVO.value, Tipo.AJUSTE_NEGATIVO.label),
]

QUANTIDADE_MAXIMA = 1_000_000


class SaldoEstoqueSerializer(serializers.ModelSerializer):
    produto_id = serializers.IntegerField(source="id", read_only=True)
    categoria = serializers.CharField(source="categoria.nome", read_only=True)
    abaixo_do_minimo = serializers.BooleanField(read_only=True)

    class Meta:
        model = Produto
        fields = [
            "produto_id",
            "codigo_interno",
            "nome",
            "categoria",
            "unidades_por_caixa",
            "estoque_atual_unidades",
            "estoque_minimo_unidades",
            "abaixo_do_minimo",
            "ativo",
        ]
        read_only_fields = fields


class _ProdutoResumoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Produto
        fields = ["id", "codigo_interno", "nome"]
        read_only_fields = fields


class _UsuarioResumoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Usuario
        fields = ["id", "nome"]
        read_only_fields = fields


class MovimentacaoEstoqueSerializer(serializers.ModelSerializer):
    produto = _ProdutoResumoSerializer(read_only=True)
    usuario = _UsuarioResumoSerializer(read_only=True)

    class Meta:
        model = MovimentacaoEstoque
        fields = [
            "id",
            "produto",
            "usuario",
            "tipo",
            "quantidade_unidades",
            "saldo_resultante_unidades",
            "motivo",
            "realizado_em",
        ]
        read_only_fields = fields


class EntradaEstoqueSerializer(serializers.Serializer):
    produto_id = serializers.IntegerField(min_value=1)
    modo = serializers.ChoiceField(
        choices=ModoQuantidade.choices,
        default=ModoQuantidade.UNIDADE,
        help_text="UNIDADE: quantidade em unidades. CAIXA: quantidade em caixas (convertida com unidades_por_caixa).",
    )
    quantidade = serializers.IntegerField(min_value=1, max_value=QUANTIDADE_MAXIMA)
    motivo = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class AjusteEstoqueSerializer(serializers.Serializer):
    produto_id = serializers.IntegerField(min_value=1)
    tipo = serializers.ChoiceField(choices=TIPOS_AJUSTE_CHOICES)
    quantidade_unidades = serializers.IntegerField(min_value=1, max_value=QUANTIDADE_MAXIMA)
    motivo = serializers.CharField(
        max_length=255,
        error_messages={"blank": "Informe o motivo do ajuste.", "required": "Informe o motivo do ajuste."},
    )
