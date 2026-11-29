from rest_framework import serializers

from apps.core.choices import FormaPagamento, ModoQuantidade
from apps.usuarios.serializers import UsuarioNomeSerializer

from .constants import MAX_ITENS_POR_VENDA, MAX_PAGAMENTOS_POR_VENDA, MAX_QUANTIDADE_POR_ITEM
from .models import ItemVenda, Pagamento, Venda

# --- Saída -----------------------------------------------------------------


class ItemVendaSerializer(serializers.ModelSerializer):
    produto_id = serializers.IntegerField(read_only=True)
    produto_nome = serializers.CharField(source="produto.nome", read_only=True)
    produto_codigo_interno = serializers.CharField(source="produto.codigo_interno", read_only=True)

    class Meta:
        model = ItemVenda
        fields = [
            "id",
            "produto_id",
            "produto_nome",
            "produto_codigo_interno",
            "modo_venda",
            "quantidade",
            "unidades_por_caixa_snapshot",
            "quantidade_unidades_baixadas",
            "preco_unitario_centavos_snapshot",
            "subtotal_centavos",
        ]
        read_only_fields = fields


class PagamentoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Pagamento
        fields = ["forma", "valor_aplicado_centavos", "valor_recebido_centavos", "troco_centavos"]
        read_only_fields = fields


class VendaResumoSerializer(serializers.ModelSerializer):
    atendente = UsuarioNomeSerializer(read_only=True)
    autorizador_cancelamento = UsuarioNomeSerializer(read_only=True, allow_null=True)
    pagamentos = PagamentoSerializer(many=True, read_only=True)
    troco_centavos = serializers.IntegerField(read_only=True)

    class Meta:
        model = Venda
        fields = [
            "id",
            "caixa",
            "atendente",
            "operacao_uid",
            "realizada_em",
            "status",
            "total_centavos",
            "troco_centavos",
            "pagamentos",
            "cancelada_em",
            "autorizador_cancelamento",
            "motivo_cancelamento",
        ]
        read_only_fields = fields


class VendaDetalheSerializer(VendaResumoSerializer):
    itens = ItemVendaSerializer(many=True, read_only=True)

    class Meta(VendaResumoSerializer.Meta):
        fields = VendaResumoSerializer.Meta.fields[:6] + ["itens"] + VendaResumoSerializer.Meta.fields[6:]
        read_only_fields = fields


# --- Entrada ---------------------------------------------------------------


class ItemEntradaSerializer(serializers.Serializer):
    produto_id = serializers.IntegerField(min_value=1)
    modo_venda = serializers.ChoiceField(choices=ModoQuantidade.choices, default=ModoQuantidade.UNIDADE)
    quantidade = serializers.IntegerField(min_value=1, max_value=MAX_QUANTIDADE_POR_ITEM)


class PagamentoEntradaSerializer(serializers.Serializer):
    forma = serializers.ChoiceField(choices=FormaPagamento.choices)
    valor_aplicado_centavos = serializers.IntegerField(
        min_value=1, help_text="Parte do total quitada por esta forma (em dinheiro, sem o troco)."
    )
    valor_recebido_centavos = serializers.IntegerField(
        min_value=1,
        required=False,
        allow_null=True,
        help_text="Somente DINHEIRO: quanto o cliente entregou. O troco é calculado pelo servidor.",
    )


class FinalizarVendaSerializer(serializers.Serializer):
    """Totais, subtotais e troco enviados pelo front são ignorados: o servidor recalcula tudo."""

    operacao_uid = serializers.CharField(
        max_length=64,
        help_text="UUID gerado pelo front a cada tentativa de finalização. Reenviar o mesmo valor "
                  "devolve a venda já registrada (200) em vez de criar outra.",
    )
    itens = ItemEntradaSerializer(many=True, allow_empty=False, max_length=MAX_ITENS_POR_VENDA)
    pagamentos = PagamentoEntradaSerializer(
        many=True,
        allow_empty=False,
        max_length=MAX_PAGAMENTOS_POR_VENDA,
        help_text="Um ou mais pagamentos, em qualquer combinação de formas (a mesma forma pode se repetir). "
                  "A soma de valor_aplicado_centavos deve ser igual ao total da venda.",
    )


class CancelarVendaSerializer(serializers.Serializer):
    motivo = serializers.CharField(
        max_length=255,
        error_messages={"blank": "Informe o motivo do cancelamento.", "required": "Informe o motivo do cancelamento."},
    )
    autorizador_username = serializers.CharField(
        required=False, allow_blank=True, help_text="Obrigatório quando quem cancela é atendente."
    )
    autorizador_senha = serializers.CharField(
        required=False, allow_blank=True, write_only=True, style={"input_type": "password"},
        trim_whitespace=False, help_text="Senha do administrador que autoriza o cancelamento.",
    )
