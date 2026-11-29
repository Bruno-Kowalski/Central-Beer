from rest_framework import serializers

from apps.core.choices import FormaPagamento
from apps.usuarios.serializers import UsuarioNomeSerializer

from .models import Caixa, ConferenciaCaixa, MovimentacaoCaixa


class ValoresPorFormaSerializer(serializers.Serializer):
    """Valores em centavos por forma de pagamento."""

    DINHEIRO = serializers.IntegerField()
    PIX = serializers.IntegerField()
    DEBITO = serializers.IntegerField()
    CREDITO = serializers.IntegerField()


class ConferenciaCaixaSerializer(serializers.ModelSerializer):
    class Meta:
        model = ConferenciaCaixa
        fields = ["forma_pagamento", "valor_esperado_centavos", "valor_conferido_centavos", "diferenca_centavos"]
        read_only_fields = fields


class MovimentacaoCaixaSerializer(serializers.ModelSerializer):
    usuario = UsuarioNomeSerializer(read_only=True)

    class Meta:
        model = MovimentacaoCaixa
        fields = ["id", "caixa", "usuario", "tipo", "valor_centavos", "motivo", "realizado_em"]
        read_only_fields = fields


class CaixaSerializer(serializers.ModelSerializer):
    operador_abertura = UsuarioNomeSerializer(read_only=True)
    operador_fechamento = UsuarioNomeSerializer(read_only=True, allow_null=True)
    conferencias = ConferenciaCaixaSerializer(many=True, read_only=True)

    class Meta:
        model = Caixa
        fields = [
            "id",
            "status",
            "aberto_em",
            "operador_abertura",
            "valor_inicial_centavos",
            "fechado_em",
            "operador_fechamento",
            "conferencias",
        ]
        read_only_fields = fields


# --- Entrada ---------------------------------------------------------------


class AberturaCaixaSerializer(serializers.Serializer):
    valor_inicial_centavos = serializers.IntegerField(
        min_value=0, help_text="Fundo de troco em dinheiro, em centavos."
    )


class NovaMovimentacaoCaixaSerializer(serializers.Serializer):
    tipo = serializers.ChoiceField(choices=MovimentacaoCaixa.Tipo.choices)
    valor_centavos = serializers.IntegerField(min_value=1)
    motivo = serializers.CharField(
        max_length=255,
        error_messages={"blank": "Informe o motivo.", "required": "Informe o motivo."},
    )


class ConferenciaInformadaSerializer(serializers.Serializer):
    forma_pagamento = serializers.ChoiceField(choices=FormaPagamento.choices)
    valor_conferido_centavos = serializers.IntegerField(min_value=0)


class FechamentoCaixaSerializer(serializers.Serializer):
    conferencias = ConferenciaInformadaSerializer(
        many=True,
        help_text="Valor contado/conferido por forma de pagamento. Forma não informada conta como 0.",
    )

    def validate_conferencias(self, itens):
        formas = [item["forma_pagamento"] for item in itens]
        repetidas = sorted({f for f in formas if formas.count(f) > 1})
        if repetidas:
            raise serializers.ValidationError(f"Forma de pagamento repetida: {', '.join(repetidas)}.")
        return itens

    def conferidos(self):
        return {item["forma_pagamento"]: item["valor_conferido_centavos"] for item in self.validated_data["conferencias"]}


# --- Resumo ----------------------------------------------------------------


class _VendasResumoSerializer(serializers.Serializer):
    quantidade = serializers.IntegerField()
    total_centavos = serializers.IntegerField()
    por_forma = ValoresPorFormaSerializer()


class _CancelamentosResumoSerializer(serializers.Serializer):
    quantidade = serializers.IntegerField(source="cancelamentos_quantidade")
    total_centavos = serializers.IntegerField(source="cancelamentos_total_centavos")


class ResumoCaixaSerializer(serializers.Serializer):
    caixa = CaixaSerializer()
    valor_inicial_centavos = serializers.IntegerField()
    vendas = _VendasResumoSerializer()
    cancelamentos = _CancelamentosResumoSerializer(source="vendas")
    reforcos_centavos = serializers.IntegerField()
    retiradas_centavos = serializers.IntegerField()
    esperado_por_forma = ValoresPorFormaSerializer(
        help_text="DINHEIRO = inicial + vendas em dinheiro + reforços − retiradas; demais = vendas finalizadas."
    )
